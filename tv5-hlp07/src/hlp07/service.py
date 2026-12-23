"""Inference service for HLP-AI-02: filter -> hybrid retrieve -> rerank -> Top-5 + abstain.
No Odoo imports: the Odoo side only needs to call `Retriever.retrieve()` with plain dicts."""
import hashlib, json, time
import numpy as np
from .common import tokens, permitted
from .features import BM25, l2

DTYPES = ["kb_article", "runbook", "resolved_ticket", "internal_note"]
FEATURE_NAMES = ["dense", "dense_rank", "bm25", "bm25_rank", "bm25_abs", "dense_gap", "version_match", "product_match",
                 "status_active", "err_match"] + [f"type_{t}" for t in DTYPES]
MODEL_VERSION = "hlp-ai-02-0.1.0"


def corpus_version(docs):
    h = hashlib.sha256()
    for d in sorted(docs, key=lambda x: x["doc_id"]):
        h.update(f"{d['doc_id']}|{d['status']}|{d['version']}|{d['acl']}".encode())
    return h.hexdigest()[:12]


class Retriever:
    def __init__(self, docs, encoder, reranker=None, abstain_thr=0.5, pool=50, use_bm25=True):
        self.docs, self.enc, self.reranker, self.thr, self.pool = docs, encoder, reranker, abstain_thr, pool
        self.D = encoder.embed_texts([d["title"] + " " + d["body"] for d in docs])
        self.bm25 = BM25([d["title"] + " " + d["body"] for d in docs])
        self.doc_toks = [set(tokens(d["title"] + " " + d["body"])) for d in docs]
        self.corpus_version = corpus_version(docs)
        self.use_bm25 = use_bm25

    # ---- filters -------------------------------------------------------
    def allowed_idx(self, ctx, validity_filter=True):
        out = []
        for i, d in enumerate(self.docs):
            if not permitted(ctx["user_group"], d["acl"]):            # ACL: ALWAYS enforced
                continue
            if validity_filter and not (d["status"] == "active" and d["version"] == ctx["version"]):
                continue
            out.append(i)
        return np.array(out, dtype=int)

    # ---- scoring -------------------------------------------------------
    def _scores(self, ctx):
        q = self.enc.embed_texts([f"{ctx['text']} odoo {ctx['version']}"])[0]
        return self.D @ q, self.bm25.scores(f"{ctx['text']} odoo {ctx['version']}")

    def features(self, ctx, idx, dense, bm):
        dd, bb = dense[idx], bm[idx]
        dr = np.empty(len(idx)); dr[np.argsort(-dd)] = np.arange(len(idx))
        br = np.empty(len(idx)); br[np.argsort(-bb)] = np.arange(len(idx))
        qtok = tokens(ctx["text"])
        qerr = {t for t in qtok if "error-" in t}
        rows = []
        for k, i in enumerate(idx):
            d = self.docs[i]
            pm = 0.5 if not ctx.get("product") else float(ctx["product"] == d["product"])
            rows.append([dd[k], np.log1p(dr[k]), bb[k] / (bb.max() + 1e-6), np.log1p(br[k]),
                         bb[k] / (len(qtok) + 1), dd[k] - dd.max(),
                         float(d["version"] == ctx["version"]), pm, float(d["status"] == "active"),
                         float(bool(qerr & self.doc_toks[i]))] + [float(d["doc_type"] == t) for t in DTYPES])
        return np.array(rows, dtype=np.float32)

    def rank(self, ctx, validity_filter=True, mode="full"):
        """mode: 'bm25' | 'dense' | 'full'. Returns (doc_indices_sorted, scores)."""
        idx = self.allowed_idx(ctx, validity_filter)
        if len(idx) == 0:
            return idx, np.array([])
        dense, bm = self._scores(ctx)
        if mode == "bm25":
            o = np.argsort(-bm[idx]); return idx[o], bm[idx][o]
        if mode == "dense" or self.reranker is None:
            o = np.argsort(-dense[idx]); return idx[o], dense[idx][o]
        cand = set(idx[np.argsort(-dense[idx])[:self.pool]]) | set(idx[np.argsort(-bm[idx])[:self.pool]])
        cand = np.array(sorted(cand))
        p = self.reranker.predict_proba(self.features(ctx, cand, dense, bm))[:, 1]
        o = np.argsort(-p)
        return cand[o], p[o]

    # ---- public API ----------------------------------------------------
    def retrieve(self, ctx, k=5, validity_filter=True, mode="full", thr=None):
        t0 = time.time()
        thr = self.thr if thr is None else thr
        idx, sc = self.rank(ctx, validity_filter, mode)
        abstained = len(idx) == 0 or sc[0] < thr
        top = []
        for r, (i, s) in enumerate(zip(idx[:k], sc[:k]), 1):
            d = self.docs[i]
            top.append(dict(rank=r, doc_id=d["doc_id"], title=d["title"], source=d["source"], version=d["version"],
                            doc_type=d["doc_type"], excerpt=d["snippet"], score=round(float(s), 4)))
        key = hashlib.sha256(json.dumps([ctx.get("ctx_id"), ctx["text"], ctx["version"], ctx["user_group"],
                                         self.corpus_version, MODEL_VERSION]).encode()).hexdigest()[:24]
        return dict(model_version=MODEL_VERSION, corpus_version=self.corpus_version, idempotency_key=key,
                    input_snapshot=dict(ctx_id=ctx.get("ctx_id"), version=ctx["version"], user_group=ctx["user_group"]),
                    abstained=bool(abstained), insufficient_evidence=bool(abstained),
                    top5=[] if abstained else top, state="draft_for_agent_review",
                    latency_ms=round((time.time() - t0) * 1000, 1))

    def verify_before_publish(self, proposal, user_group, version):
        """Worker re-check (ACL + validity) right before results leave the system."""
        by_id = {d["doc_id"]: d for d in self.docs}
        if proposal["corpus_version"] != self.corpus_version:
            return dict(proposal, state="expired", top5=[], reason="corpus_changed")
        keep = [t for t in proposal["top5"]
                if permitted(user_group, by_id[t["doc_id"]]["acl"])
                and by_id[t["doc_id"]]["status"] == "active" and by_id[t["doc_id"]]["version"] == version]
        if len(keep) != len(proposal["top5"]):
            return dict(proposal, state="blocked", top5=[], reason="permission_or_version_revoked")
        return proposal


def safe_retrieve(retriever, ctx, **kw):
    """Core helpdesk flows must never depend on the AI model: any failure -> state 'unavailable'."""
    try:
        return retriever.retrieve(ctx, **kw)
    except Exception as e:  # model down / timeout / bad artifact
        return dict(model_version=MODEL_VERSION, state="unavailable", abstained=True, top5=[],
                    insufficient_evidence=True, error=type(e).__name__, idempotency_key=None)
