import os, pickle, json, time
import numpy as np, yaml
from collections import defaultdict
from sklearn.ensemble import HistGradientBoostingClassifier
from .common import DATA, ART, read_jsonl
from .features import TextVectorizer, lsa_init
from .encoder import DenseEncoder, finetune
from .service import Retriever
from .metrics import ranking_metrics


def load(cfg_path=None):
    cfg = yaml.safe_load(open(cfg_path or os.path.join(os.path.dirname(__file__), "..", "..", "configs", "default.yaml")))
    docs = read_jsonl(os.path.join(DATA, "corpus.jsonl"))
    ctxs = read_jsonl(os.path.join(DATA, "contexts.jsonl"))
    pairs = read_jsonl(os.path.join(DATA, "pairs.jsonl"))
    return cfg, docs, ctxs, pairs


def split(ctxs, name):
    return [c for c in ctxs if c["split"] == name]


def balanced_threshold(top1, answerable, max_false_abstain=0.10):
    """Abstain threshold: highest cut-off whose false-abstain rate on answerable
    contexts stays <= max_false_abstain (so the agent is not spammed with 'no evidence').
    Returns (threshold, abstain recall on the unanswerable contexts it was calibrated on)."""
    top1, answerable = np.asarray(top1, float), np.asarray(answerable, bool)
    thr = float(np.quantile(top1[answerable], max_false_abstain))
    una = top1[~answerable]
    return thr, float((una < thr).mean()) if len(una) else float("nan")


def reranker_rows(R, ctx, pool):
    idx = R.allowed_idx(ctx, validity_filter=False)
    dense, bm = R._scores(ctx)
    cand = np.array(sorted(set(idx[np.argsort(-dense[idx])[:pool]]) | set(idx[np.argsort(-bm[idx])[:pool]])))
    X = R.features(ctx, cand, dense, bm)
    rel = set(ctx["relevant"])
    y = np.array([R.docs[i]["doc_id"] in rel for i in cand], dtype=int)
    return X, y


def fit_reranker(R, ctxs, rcfg):
    mk = lambda: HistGradientBoostingClassifier(max_iter=rcfg["max_iter"], max_depth=rcfg["max_depth"],
                                                learning_rate=rcfg["learning_rate"], random_state=0)
    rows = [reranker_rows(R, c, rcfg["pool"]) for c in ctxs]
    X = np.vstack([r[0] for r in rows]); y = np.concatenate([r[1] for r in rows])
    g = np.concatenate([[i] * len(r[1]) for i, r in enumerate(rows)])
    final = mk().fit(X, y)
    # out-of-fold top-1 probabilities in the production regime (validity filter ON) for abstain calibration
    folds = np.arange(len(ctxs)) % 5
    top1 = np.zeros(len(ctxs))
    for f in range(5):
        tr = np.isin(g, np.where(folds != f)[0])
        m = mk().fit(X[tr], y[tr])
        for ci in np.where(folds == f)[0]:
            idx = R.allowed_idx(ctxs[ci], True)
            if len(idx) == 0:
                top1[ci] = 0; continue
            dense, bm = R._scores(ctxs[ci])
            cand = np.array(sorted(set(idx[np.argsort(-dense[idx])[:rcfg["pool"]]]) | set(idx[np.argsort(-bm[idx])[:rcfg["pool"]]])))
            top1[ci] = m.predict_proba(R.features(ctxs[ci], cand, dense, bm))[:, 1].max()
    thr, bacc = balanced_threshold(top1, [c["answerable"] for c in ctxs])
    return final, thr, bacc


def simple_top1(R, ctxs, mode):
    out = []
    for c in ctxs:
        idx, sc = R.rank(c, True, mode)
        out.append(sc[0] if len(sc) else -1.0)
    return out


def val_mrr_fn(vec, docs, val):
    def f(E):
        enc = DenseEncoder(vec, E)
        R = Retriever(docs, enc, None)
        ms = [ranking_metrics([docs[i]["doc_id"] for i in R.rank(c, False, "dense")[0]], c["relevant"])
              for c in val if c["relevant"]]
        return float(np.mean([m["mrr10"] for m in ms]))
    return f


def train_all(cfg_path=None, log=print):
    cfg, docs, ctxs, pairs = load(cfg_path)
    os.makedirs(ART, exist_ok=True)
    train, val = split(ctxs, "train"), split(ctxs, "val")
    ecfg = dict(cfg["encoder"]); ecfg["seed"] = cfg["seed"]
    t0 = time.time()
    vec = TextVectorizer(ecfg["hash_features"] ).fit([d["title"] + " " + d["body"] for d in docs] +
                                                      [c["text"] for c in train])
    Xd = vec.transform([d["title"] + " " + d["body"] for d in docs])
    E0 = lsa_init(Xd, ecfg["dim"])
    log(f"vectorizer + LSA init: {time.time() - t0:.1f}s, E0 {E0.shape}")
    tpairs = [p for p in pairs if p["ctx_id"] in {c["ctx_id"] for c in train}]
    vf = val_mrr_fn(vec, docs, val)
    log(f"frozen LSA val dense MRR@10 (no validity filter) = {vf(E0):.3f}")
    out = {}
    variants = {"finetuned": True, "ablation_no_hard_negatives": False}
    for name, use_hard in variants.items():
        log(f"[{name}] fine-tuning encoder (hard negatives={use_hard})")
        c = dict(ecfg, use_hard_negatives=use_hard)
        E = finetune(vec, E0, train, docs, tpairs, c, log=log, val_fn=vf)
        DenseEncoder(vec, E).save(os.path.join(ART, f"encoder_{name}.pkl"))
        enc = DenseEncoder.load(os.path.join(ART, f"encoder_{name}.pkl"))   # same fp16 weights as at inference
        R = Retriever(docs, enc, None)
        rr, thr, bacc = fit_reranker(R, val, cfg["reranker"])
        log(f"[{name}] reranker fitted; abstain thr={thr:.3f} (val abstain recall {bacc:.3f} at <=10% false abstain)")
        pickle.dump(rr, open(os.path.join(ART, f"reranker_{name}.pkl"), "wb"))
        out[name] = dict(thr=thr, val_balanced_acc=bacc)
    DenseEncoder(vec, E0).save(os.path.join(ART, "encoder_frozen.pkl"))
    enc0 = DenseEncoder.load(os.path.join(ART, "encoder_frozen.pkl"))
    # thresholds for baselines
    R0 = Retriever(docs, enc0, None)
    out["frozen"] = dict(thr=balanced_threshold(simple_top1(R0, val, "dense"), [c["answerable"] for c in val])[0])
    out["bm25"] = dict(thr=balanced_threshold(simple_top1(R0, val, "bm25"), [c["answerable"] for c in val])[0])
    Rft = Retriever(docs, DenseEncoder.load(os.path.join(ART, "encoder_finetuned.pkl")), None)
    out["finetuned_dense_only"] = dict(thr=balanced_threshold(simple_top1(Rft, val, "dense"), [c["answerable"] for c in val])[0])
    json.dump(out, open(os.path.join(ART, "thresholds.json"), "w"), indent=2)
    log(f"training done in {time.time() - t0:.0f}s")
    return out


if __name__ == "__main__":
    train_all()
