"""Two-tower sparse encoder. Initialised from LSA (= the 'frozen embeddings' baseline),
then fine-tuned with a contrastive (multi-positive InfoNCE) loss using hard negatives.
Pure numpy/scipy, so it trains on a laptop CPU in about a minute."""
import numpy as np, pickle, time
from collections import defaultdict
from .features import l2


class DenseEncoder:
    def __init__(self, vec, E):
        self.vec, self.E = vec, E

    def embed_texts(self, texts):
        return l2(np.asarray(self.vec.transform(texts) @ self.E))

    def save(self, path):
        pickle.dump(dict(vec=self.vec, E=self.E.astype(np.float16)), open(path, "wb"))

    @staticmethod
    def load(path):
        d = pickle.load(open(path, "rb")); return DenseEncoder(d["vec"], d["E"].astype(np.float32))


def finetune(vec, E0, ctx_rows, doc_rows, pairs, cfg, log=print, val_fn=None):
    """ctx_rows: list of ctx dicts (train split), doc_rows: list of doc dicts (whole corpus)
    pairs: list of pair dicts for train contexts."""
    rng = np.random.default_rng(cfg.get("seed", 0))
    tau, lr, lam = cfg["tau"], cfg["lr"], cfg["l2_to_init"]
    use_hard = cfg["use_hard_negatives"]
    doc_idx = {d["doc_id"]: i for i, d in enumerate(doc_rows)}
    Xd_all = vec.transform([d["title"] + " " + d["body"] for d in doc_rows])
    # query text = ticket text + version string (the metadata the service also knows)
    ctx_text = lambda c: f"{c['text']} odoo {c['version']}"
    Xq_all = vec.transform([ctx_text(c) for c in ctx_rows])
    pos, hard = defaultdict(list), defaultdict(list)
    for p in pairs:
        if p["label"] == 1:
            pos[p["ctx_id"]].append(doc_idx[p["doc_id"]])
        elif p["neg_type"].startswith("hard"):
            hard[p["ctx_id"]].append(doc_idx[p["doc_id"]])
    qids = [i for i, c in enumerate(ctx_rows) if pos[c["ctx_id"]]]
    E = E0.copy(); m = np.zeros_like(E); v = np.zeros_like(E); t = 0
    best_E, best_v = E.copy(), -1.0
    B = cfg["batch"]
    for ep in range(cfg["epochs"]):
        rng.shuffle(qids); tot = 0.0
        for s in range(0, len(qids), B):
            batch = qids[s:s + B]
            cand = []
            for qi in batch:
                cid = ctx_rows[qi]["ctx_id"]
                cand += pos[cid]
                if use_hard and hard[cid]:
                    h = hard[cid]
                    cand += list(rng.choice(h, size=min(cfg["hard_per_query"], len(h)), replace=False))
            cand += list(rng.integers(0, len(doc_rows), cfg["random_negs"]))
            cand = np.array(sorted(set(cand)))
            col = {d: j for j, d in enumerate(cand)}
            Xq, Xd = Xq_all[batch], Xd_all[cand]
            Zq, Zd = np.asarray(Xq @ E), np.asarray(Xd @ E)
            nq, nd = np.linalg.norm(Zq, axis=1, keepdims=True) + 1e-8, np.linalg.norm(Zd, axis=1, keepdims=True) + 1e-8
            Uq, Ud = Zq / nq, Zd / nd
            L = (Uq @ Ud.T) / tau
            mask = np.zeros_like(L)
            for r, qi in enumerate(batch):
                for d in pos[ctx_rows[qi]["ctx_id"]]:
                    mask[r, col[d]] = 1
            L -= L.max(1, keepdims=True)
            ex = np.exp(L); pa = ex / ex.sum(1, keepdims=True)
            exp_pos = ex * mask; pp = exp_pos / exp_pos.sum(1, keepdims=True)
            tot += float(-np.log((exp_pos.sum(1) / ex.sum(1)) + 1e-12).mean())
            dL = (pa - pp) / len(batch)
            dUq, dUd = dL @ Ud / tau, dL.T @ Uq / tau
            dZq = (dUq - Uq * (Uq * dUq).sum(1, keepdims=True)) / nq
            dZd = (dUd - Ud * (Ud * dUd).sum(1, keepdims=True)) / nd
            g = np.asarray(Xq.T @ dZq) + np.asarray(Xd.T @ dZd) + 2 * lam * (E - E0)
            t += 1
            m = 0.9 * m + 0.1 * g; v = 0.999 * v + 0.001 * g * g
            E -= lr * (m / (1 - 0.9 ** t)) / (np.sqrt(v / (1 - 0.999 ** t)) + 1e-8)
        if val_fn:
            sc = val_fn(E)
            if sc > best_v:
                best_v, best_E = sc, E.copy()
            log(f"  epoch {ep + 1:3d}/{cfg['epochs']} loss={tot / max(1, len(qids) // B):.4f} val_mrr={sc:.3f}"
                f"{' *' if best_v == sc else ''}")
    return best_E if val_fn else E
