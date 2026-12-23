# Gợi ý cập nhật Jira + PR (HLP-9 / HLP-07)

Branch: `feat/HLP-MF-07-retrieval` (trên fork của TV5, chỉ TV1 merge)

Commit mẫu:
- `feat(HLP-MF-07): add synthetic dataset generator and splits`
- `feat(HLP-MF-07): add BM25, frozen LSA baselines and fine-tuned two-tower encoder`
- `feat(HLP-MF-07): add reranker, abstain calibration and Top-5 service`
- `test(HLP-MF-07): add 30 integration cases and evaluation report`

Comment Jira: "Đã có pipeline retrieval/reranker (data 640 ctx / 2.246 candidates / 9.477 cặp, 2 baseline, 3 ablation,
metric + CI, 30 ca tích hợp 28/30 đạt, phân tích lỗi). Còn thiếu: dữ liệu thật, ánh xạ RQ-AI, tích hợp Odoo thật. Link PR: ..."
Chuyển trạng thái: To Do -> In Progress (chưa Done vì còn các mục trên).

Checklist PR (theo cổng duyệt của nhóm): truy vết MF-07/AC-07; không sửa core; không sudo; không commit PII/trọng số lớn
(`artifacts/*.pkl` bị gitignore); 2 baseline + 2 ablation; metric/CI; chạy offline.
