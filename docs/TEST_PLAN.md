# Kế hoạch và Kịch bản Kiểm thử (Test Plan & UAT)

## 1. Kiểm thử Thủ công (UAT)
| Mã Test | Hạng mục | Thao tác thực hiện | Kết quả kỳ vọng |
| :--- | :--- | :--- | :--- |
| **EQ-T01** | Cài đặt | Cài `Lab Equipment` trên DB sạch | App hiển thị, có sẵn 3 danh mục mặc định |
| **EQ-T02** | Tính toán | Tạo thiết bị `quantity=3`, `unit_price=12000000` | `total_value = 36,000,000 VND` |
| **EQ-T03** | Cập nhật | Sửa `quantity=2` | `total_value` tự cập nhật thành `24,000,000 VND` |
| **EQ-T04** | Ràng buộc | Nhập `quantity=0` hoặc `-1` | Hệ thống chặn lưu và báo lỗi constraint |
| **EQ-T05** | Ràng buộc | Nhập `unit_price=-1` | Hệ thống chặn lưu và báo lỗi constraint |
| **EQ-T06** | Trùng mã | Tạo thiết bị thứ 2 có trùng `code` | Bị từ chối bởi `UNIQUE(code)` |
| **EQ-T09** | Phân quyền | Đăng nhập user nội bộ thường và thử xóa thiết bị | Báo lỗi `AccessError` (không được xóa) |
| **EQ-T10** | Bảo mật | Truy cập model bằng user Portal | Bị từ chối quyền đọc (`AccessError`) |
| **SO-T01** | Kế thừa | Nhập `PRJ-2026-001` trên báo giá và lưu | Giá trị lưu chính xác trên form |
| **SO-T02** | Nhân bản | Duplicate báo giá đã có mã dự án | Báo giá mới để trống trường `lab_project_code` |
| **OPS-T01** | Bền vững | Chạy `docker compose down` rồi `up -d` | Toàn bộ dữ liệu và chứng từ vẫn nguyên vẹn |
| **OPS-T02** | Backup | Backup ZIP `odoo_lab` và restore sang DB mới | Dữ liệu và tệp đính kèm khớp hoàn toàn |

## 2. Kiểm thử Tự động (Automated Test)
Chạy bộ test `TransactionCase` trên database sạch `odoo_test`:
```bash
docker compose stop web
docker compose run --rm web odoo -d odoo_test -i lab_equipment --test-enable --test-tags /lab_equipment --stop-after-init --no-http
docker compose up -d web
```
