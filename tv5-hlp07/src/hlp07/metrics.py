import numpy as np


def ranking_metrics(ranked_ids, relevant, k=5):
    rel = set(relevant)
    if not rel:
        return None
    top = ranked_ids[:k]
    hit = float(any(d in rel for d in top))
    rec = len(rel & set(top)) / min(len(rel), k)
    rr = 0.0
    for i, d in enumerate(ranked_ids[:10], 1):
        if d in rel:
            rr = 1.0 / i; break
    dcg = sum(1.0 / np.log2(i + 1) for i, d in enumerate(ranked_ids[:10], 1) if d in rel)
    idcg = sum(1.0 / np.log2(i + 1) for i in range(1, min(len(rel), 10) + 1))
    return dict(hit5=hit, recall5=rec, mrr10=rr, ndcg10=dcg / idcg)


def bootstrap_ci(values, n=1000, seed=0):
    v = np.asarray(values, dtype=float)
    if len(v) == 0:
        return (float("nan"),) * 3
    rng = np.random.default_rng(seed)
    means = np.array([v[rng.integers(0, len(v), len(v))].mean() for _ in range(n)])
    return float(v.mean()), float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))
