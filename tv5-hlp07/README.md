# HLP-07 / HLP-AI-02: Retrieval + Reranker cho ERP Helpdesk (TV5)

Pipeline CPU-only (numpy, scipy, scikit-learn): dữ liệu -> baseline -> fine-tune -> reranker -> abstain -> đánh giá -> test tích hợp.

```bash
pip install -r requirements.txt
./run_all.sh            # ~4 phút; sinh data/, artifacts/, reports/
```
- Báo cáo đầy đủ: `docs/HLP-07_report.md` (đọc mục 8 về giới hạn)
- Số liệu: `reports/results.md`, `reports/metrics.json`; lỗi: `reports/error_analysis.csv`; 30 ca: `reports/integration_cases.json`
- Tích hợp Odoo: `docs/INTEGRATION.md`; Jira/PR: `docs/JIRA_PR.md`
- Dữ liệu trong `data/` là **tổng hợp**, không có PII. Checkpoint (`artifacts/*.pkl`) không commit; tạo lại bằng `python -m hlp07.pipeline` (đặt `PYTHONPATH=src`).
