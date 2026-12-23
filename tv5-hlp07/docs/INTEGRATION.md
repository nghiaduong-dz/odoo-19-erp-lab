# Hợp đồng tích hợp HLP-AI-02 với Odoo (TV5, TV1, TV4)

Chỉ là hợp đồng: tên field cần chốt ở G0 (xem `TODO(G0)` trong `src/hlp07/odoo_adapter.py`).

## Gọi
```python
from hlp07.service import Retriever, safe_retrieve
ctx = ticket_to_context(ticket_dict, user_group_xml_ids, product_version="19.0")
result = safe_retrieve(retriever, ctx, k=5)          # không bao giờ ném lỗi
vals = proposal_vals(result, ticket_id)               # -> erp.helpdesk.ai.proposal
```

## Đầu ra (`result`)
| Field | Ý nghĩa |
|---|---|
| top5[] | rank, doc_id, title, source, version, doc_type, excerpt, score |
| abstained / insufficient_evidence | true: **không đủ căn cứ**, top5 rỗng |
| state | `draft_for_agent_review` (chờ kỹ thuật viên duyệt), `unavailable` (model lỗi), `expired`/`blocked` (sau verify) |
| idempotency_key | gọi lặp cùng business key không sinh proposal/job trùng |
| model_version, corpus_version | truy vết; đổi corpus -> proposal hết hiệu lực |

## Quy tắc bắt buộc phía Odoo
- Trước khi hiển thị/export: gọi `retriever.verify_before_publish(proposal, user_group_hiện_tại, version_ticket)`.
- Không `sudo()`; quyền tính theo user thật, kiểm tra cả URL trực tiếp, RPC, export, download.
- Proposal chỉ là gợi ý; không tự gửi khách, không tự đóng ticket, không tự đặt SLA.
- Model lỗi/timeout: dùng `safe_retrieve`, luồng core vẫn chạy.
