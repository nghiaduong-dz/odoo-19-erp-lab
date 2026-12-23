import os, json, csv, pickle, time
import numpy as np
from collections import defaultdict
from .common import ART, REP, permitted
from .pipeline import load, split
from .encoder import DenseEncoder
from .service import Retriever
from .metrics import ranking_metrics, bootstrap_ci


def build(docs, name, reranker=None):
    enc = DenseEncoder.load(os.path.join(ART, f"encoder_{name}.pkl"))
    rr = pickle.load(open(os.path.join(ART, f"reranker_{reranker}.pkl"), "rb")) if reranker else None
    return Retriever(docs, enc, rr)


def run(R, ctxs, mode, vfilter, thr):
    out = []
    for c in ctxs:
        t0 = time.time()
        idx, sc = R.rank(c, vfilter, mode)
        ids = [R.docs[i]["doc_id"] for i in idx[:10]]
        abstain = len(idx) == 0 or sc[0] < thr
        top5 = [R.docs[i] for i in idx[:5]]
        out.append(dict(ctx=c, ids=ids, abstain=bool(abstain), top5=top5, ms=(time.time() - t0) * 1000))
    return out


def summarize(res):
    ans = [r for r in res if r["ctx"]["answerable"]]
    una = [r for r in res if not r["ctx"]["answerable"]]
    ms = [ranking_metrics(r["ids"], r["ctx"]["relevant"]) for r in ans]
    # ranking quality is measured on ALL answerable ctxs, ignoring abstain (abstain reported separately)
    out = {}
    for k in ("hit5", "recall5", "mrr10", "ndcg10"):
        out[k] = bootstrap_ci([m[k] for m in ms])
    viol, acl = [], 0
    for r in res:
        for d in r["top5"]:
            viol.append(float(d["status"] != "active" or d["version"] != r["ctx"]["version"]))
            acl += int(not permitted(r["ctx"]["user_group"], d["acl"]))
    out["invalid_in_top5"] = float(np.mean(viol)) if viol else 0.0
    out["acl_violations"] = acl
    out["false_abstain_rate"] = float(np.mean([r["abstain"] for r in ans])) if ans else float("nan")
    out["abstain_recall_unanswerable"] = float(np.mean([r["abstain"] for r in una])) if una else float("nan")
    tp = sum(r["abstain"] for r in una); fp = sum(r["abstain"] for r in ans)
    out["abstain_precision"] = tp / (tp + fp) if (tp + fp) else float("nan")
    out["latency_ms_p50"] = float(np.percentile([r["ms"] for r in res], 50))
    out["n_answerable"], out["n_unanswerable"] = len(ans), len(una)
    return out


def fmt(ci):
    return f"{ci[0]:.3f} [{ci[1]:.3f}, {ci[2]:.3f}]"


def categorize(r, docs_by_id, issues_feat):
    c = r["ctx"]
    top = r["top5"][0] if r["top5"] else None
    if not c["answerable"]:
        return "false_answer_unanswerable:" + c["kind"]
    if r["abstain"]:
        return "false_abstain"
    rel = set(c["relevant"])
    hit = [d for d in r["ids"][:5] if d in rel]
    if len(c["issues"]) > 1 and hit:
        covered = {docs_by_id[d]["issue_id"] for d in hit}
        if len(covered) < len(c["issues"]):
            return "multi_issue_partial_coverage"
    if top and top["doc_id"] not in rel:
        ft = top["feature"]
        wanted = {docs_by_id[d]["feature"] for d in rel}
        if ft in wanted:
            return "same_feature_wrong_failure_mode"
        wm = {docs_by_id[d]["issue_id"].split("-")[0] for d in rel}
        return "different_feature_confusion"
    return "rank1_correct_but_recall_gap"


def main(log=print):
    cfg, docs, ctxs, pairs = load()
    docs_by_id = {d["doc_id"]: d for d in docs}
    th = json.load(open(os.path.join(ART, "thresholds.json")))
    test, val = split(ctxs, "test"), split(ctxs, "val")
    Rb = build(docs, "frozen")                       # bm25 + frozen dense use same docs
    Rft = build(docs, "finetuned", "finetuned")
    Rnh = build(docs, "ablation_no_hard_negatives", "ablation_no_hard_negatives")
    Rft_dense_only = Rft
    systems = {
        "S1 BM25 (baseline 1)": (Rb, "bm25", True, th["bm25"]["thr"]),
        "S2 Frozen embeddings LSA (baseline 2)": (Rb, "dense", True, th["frozen"]["thr"]),
        "S3 Fine-tuned encoder, no reranker (ablation: -reranker)": (Rft, "dense", True, th["finetuned_dense_only"]["thr"]),
        "S4 FULL: fine-tuned + hybrid + reranker + abstain": (Rft, "full", True, th["finetuned"]["thr"]),
        "S5 Ablation: -hard negatives (encoder+reranker)": (Rnh, "full", True, th["ablation_no_hard_negatives"]["thr"]),
        "S6 Ablation: -version/validity filter (ACL kept)": (Rft, "full", False, th["finetuned"]["thr"]),
        "S7 Ablation: -hard negatives, encoder only (compare with S3)": (Rnh, "dense", True, th["finetuned_dense_only"]["thr"]),
    }
    results, store = {}, {}
    for name, (R, mode, vf, thr) in systems.items():
        res = run(R, test, mode, vf, thr)
        results[name] = summarize(res); store[name] = res
        log(f"{name}: recall@5={results[name]['recall5'][0]:.3f} mrr={results[name]['mrr10'][0]:.3f} "
            f"invalid={results[name]['invalid_in_top5']:.3f}")
    # stress regime: validity filter OFF for baselines + full to show the models' own discrimination
    stress = {}
    for name in ("S1 BM25 (baseline 1)", "S2 Frozen embeddings LSA (baseline 2)",
                 "S3 Fine-tuned encoder, no reranker (ablation: -reranker)",
                 "S7 Ablation: -hard negatives, encoder only (compare with S3)",
                 "S4 FULL: fine-tuned + hybrid + reranker + abstain"):
        R, mode, vf, thr = systems[name]
        stress[name] = summarize(run(R, test, mode, False, thr))
    # slices for the full system
    full = store["S4 FULL: fine-tuned + hybrid + reranker + abstain"]
    slices = {}
    def sl(name, f):
        sub = [r for r in full if f(r["ctx"])]
        if sub: slices[name] = summarize(sub)
    sl("seen issues", lambda c: not c["cold_start"]); sl("cold-start issues", lambda c: c["cold_start"])
    for cond in ("multi_issue", "mixed_language", "abbreviation", "typo", "no_diacritics",
                 "misleading_old_version", "version_only_in_metadata", "permission_only", "out_of_scope"):
        sl(f"condition: {cond}", lambda c, cond=cond: cond in c["conditions"])
    for g in ("portal", "agent", "internal"):
        sl(f"user group: {g}", lambda c, g=g: c["user_group"] == g)
    # error analysis over test + val with the full system
    Rf, mode, vf, thr = systems["S4 FULL: fine-tuned + hybrid + reranker + abstain"][:4]
    errs = []
    for split_name, cs in (("test", test), ("val", val)):
        for r in run(Rf, cs, mode, vf, thr):
            cat = categorize(r, docs_by_id, None)
            if cat != "rank1_correct_but_recall_gap" or (r["ctx"]["answerable"] and not r["abstain"] and
                    ranking_metrics(r["ids"], r["ctx"]["relevant"])["recall5"] < 1):
                top = r["top5"][0] if r["top5"] else None
                rel = r["ctx"]["relevant"]
                errs.append(dict(split=split_name, ctx_id=r["ctx"]["ctx_id"], category=cat, kind=r["ctx"]["kind"],
                                 user_group=r["ctx"]["user_group"], version=r["ctx"]["version"],
                                 conditions=";".join(r["ctx"]["conditions"]), abstained=r["abstain"],
                                 text=r["ctx"]["text"][:160],
                                 expected=";".join(sorted({docs_by_id[d]["issue_id"] for d in rel})) or "(none: should abstain)",
                                 got_top1=(top["doc_id"] + " " + top["issue_id"] + " " + top["version"]) if top else "(abstained)"))
    os.makedirs(REP, exist_ok=True)
    with open(os.path.join(REP, "error_analysis.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(errs[0].keys())) if errs else None
        if w: w.writeheader(); [w.writerow(e) for e in errs]
    cats = defaultdict(int)
    for e in errs: cats[e["category"]] += 1
    payload = dict(systems=results, stress_no_validity_filter=stress, slices=slices,
                   error_categories=dict(cats), n_errors=len(errs), thresholds=th)
    json.dump(payload, open(os.path.join(REP, "metrics.json"), "w"), indent=2, default=float)
    # markdown table
    L = ["# Kết quả đánh giá HLP-AI-02 (test set)", "",
         "Test: 100 contexts (60 seen, 40 cold-start; 84 answerable, 16 unanswerable). Chỉ số là mean [CI95 bootstrap].", "",
         "## Bảng 1. Production regime (ACL + validity filter bật)", "",
         "| Hệ thống | Hit@5 | Recall@5 | MRR@10 | nDCG@10 | invalid top5 | ACL vi phạm | false abstain | abstain recall |",
         "|---|---|---|---|---|---|---|---|---|"]
    for n, s in results.items():
        L.append(f"| {n} | {fmt(s['hit5'])} | {fmt(s['recall5'])} | {fmt(s['mrr10'])} | {fmt(s['ndcg10'])} | "
                 f"{s['invalid_in_top5']:.3f} | {s['acl_violations']} | {s['false_abstain_rate']:.3f} | {s['abstain_recall_unanswerable']:.3f} |")
    L += ["", "## Bảng 2. Stress regime (validity filter TẮT, ACL vẫn bật): đo khả năng tự phân biệt phiên bản", "",
          "| Hệ thống | Hit@5 | Recall@5 | MRR@10 | invalid top5 |", "|---|---|---|---|---|"]
    for n, s in stress.items():
        L.append(f"| {n} | {fmt(s['hit5'])} | {fmt(s['recall5'])} | {fmt(s['mrr10'])} | {s['invalid_in_top5']:.3f} |")
    L += ["", "## Bảng 3. Slices của hệ thống FULL", "", "| Slice | n_ans | Hit@5 | Recall@5 | MRR@10 | abstain recall |", "|---|---|---|---|---|---|"]
    for n, s in slices.items():
        L.append(f"| {n} | {s['n_answerable']} | {s['hit5'][0]:.3f} | {s['recall5'][0]:.3f} | {s['mrr10'][0]:.3f} | "
                 f"{s['abstain_recall_unanswerable']:.3f} |")
    L += ["", f"## Phân tích lỗi: {len(errs)} ca (test + val), xem error_analysis.csv", ""]
    L += [f"- {k}: {v}" for k, v in sorted(cats.items(), key=lambda x: -x[1])]
    open(os.path.join(REP, "results.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    log("\n".join(L))


if __name__ == "__main__":
    main()
