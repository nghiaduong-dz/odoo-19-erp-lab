# Helpdesk AI-01 (TV4 / HLP-8 / HLP-MF-06)

Pipeline phân loại đa nhãn, định tuyến queue, hiệu chỉnh xác suất (calibration), từ chối gán nhãn (`unknown` / `abstained`) và FastAPI service để Odoo 19 gọi sang.

> **Lưu ý:** Kết quả hiện tại chạy trên dữ liệu **sandbox (640 ticket giả lập)** để kiểm thử pipeline; chờ chốt G0 và dữ liệu thật để chạy huấn luyện chính thức.

## Cách chạy nhanh
```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python make_sandbox_data.py
.venv\Scripts\python make_splits.py
.venv\Scripts\python train_baselines.py
.venv\Scripts\python -m uvicorn api_server:app --host 127.0.0.1 --port 8000
```
Mở `http://127.0.0.1:8000/docs` để thử API.

## API Contract
- `GET /health`: kiểm tra trạng thái model & ngưỡng (`label_th`, `abstain_th`).
- `POST /predict`:
  - Request: `{"ticket_id": "TKT-001", "subject": "...", "description": "..."}`
  - Response: `{"ticket_id": "...", "predicted_labels": [...], "target_queue": "...", "abstained": false, "needs_human_review": false, "confidence": 0.94, "scores": {...}, "model_version": "..."}`
  - Quy tắc an toàn: khi `abstained = true` (hoặc lỗi kết nối API), Odoo chuyển `queue_triage_manual` để điều phối duyệt, không tự đặt SLA.