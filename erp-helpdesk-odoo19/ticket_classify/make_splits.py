import json
from collections import Counter, defaultdict
from pathlib import Path

IN_PATH = Path("data/sandbox_tickets.jsonl")
OUT_DIR = Path("data")
REPORT_PATH = Path("reports/split_report.json")


def load_jsonl(path: Path):
    with path.open("r", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def save_jsonl(path: Path, rows):
    with path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def summarize(rows):
    label_counts = Counter()
    unknown_count = 0
    for r in rows:
        if r["is_unknown"]:
            unknown_count += 1
        for lb in r["labels"]:
            label_counts[lb] += 1
    return {
        "n_tickets": len(rows),
        "n_requesters": len({r["requester_id"] for r in rows}),
        "n_unknown": unknown_count,
        "labels": dict(sorted(label_counts.items())),
    }


def main():
    rows = load_jsonl(IN_PATH)

    # Gom theo requester_id (Group Split -> không rò rỉ cùng 1 người gửi)
    groups = defaultdict(list)
    for r in rows:
        groups[r["requester_id"]].append(r)

    # Sắp xếp nhóm theo thời gian xuất hiện đầu tiên (kết hợp yếu tố thời gian)
    ordered_groups = sorted(
        groups.items(),
        key=lambda kv: min(x["created_at"] for x in kv[1]),
    )

    n = len(ordered_groups)
    n_train = int(n * 0.70)
    n_val = int(n * 0.15)

    train_rows = [r for _, g in ordered_groups[:n_train] for r in g]
    val_rows = [r for _, g in ordered_groups[n_train : n_train + n_val] for r in g]
    test_rows = [r for _, g in ordered_groups[n_train + n_val :] for r in g]

    # Kiểm tra rò rỉ (zero leakage)
    req_tr = {r["requester_id"] for r in train_rows}
    req_va = {r["requester_id"] for r in val_rows}
    req_te = {r["requester_id"] for r in test_rows}
    assert req_tr.isdisjoint(req_va) and req_tr.isdisjoint(req_te) and req_va.isdisjoint(req_te)

    id_tr = {r["ticket_id"] for r in train_rows}
    id_va = {r["ticket_id"] for r in val_rows}
    id_te = {r["ticket_id"] for r in test_rows}
    assert id_tr.isdisjoint(id_va) and id_tr.isdisjoint(id_te) and id_va.isdisjoint(id_te)

    save_jsonl(OUT_DIR / "train.jsonl", train_rows)
    save_jsonl(OUT_DIR / "val.jsonl", val_rows)
    save_jsonl(OUT_DIR / "test.jsonl", test_rows)

    report = {
        "split_strategy": "group_by_requester_ordered_by_first_timestamp (70/15/15)",
        "leakage_check": {
            "requester_overlap": 0,
            "ticket_id_overlap": 0,
            "status": "PASS",
        },
        "splits": {
            "train": summarize(train_rows),
            "val": summarize(val_rows),
            "test": summarize(test_rows),
        },
    }

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print("Chia du lieu xong (PASS zero-leakage):")
    for name, info in report["splits"].items():
        print(f"  {name:5s}: {info['n_tickets']} tickets | {info['n_requesters']} users | unknown={info['n_unknown']}")
    print(f"Da luu bao cao tai: {REPORT_PATH}")


if __name__ == "__main__":
    main()