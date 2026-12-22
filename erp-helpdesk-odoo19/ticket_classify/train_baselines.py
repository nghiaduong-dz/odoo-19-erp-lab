import json
from pathlib import Path

import joblib
import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, f1_score
from sklearn.pipeline import FeatureUnion

TAXONOMY_PATH = Path("configs/g0_draft_taxonomy.json")
DATA_DIR = Path("data")
ARTIFACT_PATH = Path("artifacts/baseline_b2.joblib")
REPORT_PATH = Path("reports/baseline_report.json")


def load_jsonl(path: Path):
    with path.open("r", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def encode_labels(rows, labels):
    Y = np.zeros((len(rows), len(labels)), dtype=int)
    idx_map = {lb: i for i, lb in enumerate(labels)}
    for r_i, row in enumerate(rows):
        for lb in row["labels"]:
            if lb in idx_map:
                Y[r_i, idx_map[lb]] = 1
    return Y


def build_vectorizer(use_char: bool):
    feats = [("word", TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True))]
    if use_char:
        feats.append(
            ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2, sublinear_tf=True))
        )
    return FeatureUnion(feats)


def fit_multilabel(X_tr, Y_tr, use_calibration: bool):
    clfs = []
    for j in range(Y_tr.shape[1]):
        base = LogisticRegression(max_iter=1000, class_weight="balanced", C=2.0)
        clf = CalibratedClassifierCV(estimator=base, method="sigmoid", cv=3) if use_calibration else base
        clf.fit(X_tr, Y_tr[:, j])
        clfs.append(clf)
    return clfs


def predict_proba_multilabel(clfs, X):
    return np.column_stack([clf.predict_proba(X)[:, 1] for clf in clfs])


def compute_ece(y_true, y_prob, n_bins=10):
    y_t = y_true.ravel()
    y_p = y_prob.ravel()
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    for i in range(n_bins):
        mask = (y_p >= bins[i]) & (y_p <= bins[i + 1] if i == n_bins - 1 else y_p < bins[i + 1])
        if np.any(mask):
            ece += np.mean(mask) * abs(np.mean(y_t[mask]) - np.mean(y_p[mask]))
    return float(ece)


def tune_thresholds(probs_val, Y_val, unk_val):
    best_abstain_th, best_unk_f1 = 0.45, -1.0
    max_p = probs_val.max(axis=1)
    for th in np.linspace(0.20, 0.80, 25):
        pred_unk = (max_p < th).astype(int)
        score = f1_score(unk_val, pred_unk, zero_division=0)
        if score > best_unk_f1:
            best_unk_f1, best_abstain_th = score, float(th)

    known_mask = ~unk_val.astype(bool)
    best_label_th, best_macro_f1 = 0.50, -1.0
    for th in np.linspace(0.25, 0.75, 21):
        preds = (probs_val[known_mask] >= th).astype(int)
        score = f1_score(Y_val[known_mask], preds, average="macro", zero_division=0)
        if score > best_macro_f1:
            best_macro_f1, best_label_th = score, float(th)

    return round(best_label_th, 3), round(best_abstain_th, 3)


def route_queue(prob_row, labels, queues, label_th, abstain_th):
    if float(prob_row.max()) < abstain_th:
        return queues["unknown"], True, []
    pred_labels = [labels[i] for i, p in enumerate(prob_row) if p >= label_th]
    if not pred_labels:
        return queues["unknown"], True, []
    if "security_incident" in pred_labels:
        return queues["security_incident"], False, pred_labels
    top_label = labels[int(np.argmax(prob_row))]
    return queues[top_label], False, pred_labels


def evaluate(rows, probs, Y_true, unk_true, labels, queues, label_th, abstain_th):
    known_mask = ~unk_true.astype(bool)
    preds_known = (probs[known_mask] >= label_th).astype(int)

    macro_f1 = f1_score(Y_true[known_mask], preds_known, average="macro", zero_division=0)
    micro_f1 = f1_score(Y_true[known_mask], preds_known, average="micro", zero_division=0)
    per_label = f1_score(Y_true[known_mask], preds_known, average=None, zero_division=0)
    rare_idx = labels.index("security_incident")
    rare_f1 = float(per_label[rare_idx])

    pred_unk = (probs.max(axis=1) < abstain_th).astype(int)
    unknown_f1 = f1_score(unk_true, pred_unk, zero_division=0)

    queue_hits = 0
    for row, p_row in zip(rows, probs):
        q, _, _ = route_queue(p_row, labels, queues, label_th, abstain_th)
        if q == row["target_queue"]:
            queue_hits += 1
    queue_acc = queue_hits / len(rows)

    ece = compute_ece(Y_true, probs)
    brier = float(brier_score_loss(Y_true.ravel(), probs.ravel()))

    return {
        "label_th": label_th,
        "abstain_th": abstain_th,
        "macro_f1": round(float(macro_f1), 4),
        "micro_f1": round(float(micro_f1), 4),
        "rare_security_f1": round(rare_f1, 4),
        "unknown_abstain_f1": round(float(unknown_f1), 4),
        "queue_routing_acc": round(float(queue_acc), 4),
        "ece": round(ece, 4),
        "brier": round(brier, 4),
    }


def main():
    tax = json.loads(TAXONOMY_PATH.read_text(encoding="utf-8"))
    labels = tax["labels"]
    queues = tax["queues"]

    tr_rows = load_jsonl(DATA_DIR / "train.jsonl")
    va_rows = load_jsonl(DATA_DIR / "val.jsonl")
    te_rows = load_jsonl(DATA_DIR / "test.jsonl")

    X_tr_txt = [r["text"] for r in tr_rows]
    X_va_txt = [r["text"] for r in va_rows]
    X_te_txt = [r["text"] for r in te_rows]

    Y_tr = encode_labels(tr_rows, labels)
    Y_va = encode_labels(va_rows, labels)
    Y_te = encode_labels(te_rows, labels)

    unk_va = np.array([int(r["is_unknown"]) for r in va_rows])
    unk_te = np.array([int(r["is_unknown"]) for r in te_rows])

    experiments = [
        ("B1_word_lr_raw", False, False, False),
        ("B2_wordchar_cal_tuned", True, True, True),
        ("Abl1_no_calibration", True, False, True),
        ("Abl2_no_char_ngram", False, True, True),
    ]

    results = {}
    print(f"{'Experiment':<24} | {'MacroF1':>7} | {'RareF1':>6} | {'UnkF1':>6} | {'QueueAcc':>8} | {'ECE':>6}")
    print("-" * 74)

    for name, use_char, use_cal, do_tune in experiments:
        vec = build_vectorizer(use_char=use_char)
        X_tr = vec.fit_transform(X_tr_txt)
        X_va = vec.transform(X_va_txt)
        X_te = vec.transform(X_te_txt)

        clfs = fit_multilabel(X_tr, Y_tr, use_calibration=use_cal)
        probs_va = predict_proba_multilabel(clfs, X_va)
        probs_te = predict_proba_multilabel(clfs, X_te)

        if do_tune:
            label_th, abstain_th = tune_thresholds(probs_va, Y_va, unk_va)
        else:
            label_th, abstain_th = 0.50, 0.50

        metrics = evaluate(te_rows, probs_te, Y_te, unk_te, labels, queues, label_th, abstain_th)
        results[name] = metrics

        print(
            f"{name:<24} | {metrics['macro_f1']:>7.4f} | {metrics['rare_security_f1']:>6.4f} | "
            f"{metrics['unknown_abstain_f1']:>6.4f} | {metrics['queue_routing_acc']:>8.4f} | {metrics['ece']:>6.4f}"
        )

        if name == "B2_wordchar_cal_tuned":
            ARTIFACT_PATH.parent.mkdir(parents=True, exist_ok=True)
            joblib.dump(
                {
                    "vectorizer": vec,
                    "classifiers": clfs,
                    "labels": labels,
                    "queues": queues,
                    "label_th": label_th,
                    "abstain_th": abstain_th,
                },
                ARTIFACT_PATH,
            )

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nDa luu model tai: {ARTIFACT_PATH}")
    print(f"Da luu ket qua tai: {REPORT_PATH}")


if __name__ == "__main__":
    main()