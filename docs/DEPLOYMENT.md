# Hướng dẫn Vận hành, Backup và Triển khai

## 1. Các lệnh vận hành Docker cơ bản
- **Khởi động hệ thống:** `docker compose up -d`
- **Khởi động lại Odoo (sau khi sửa code Python):** `docker compose restart web`
- **Nâng cấp module (sau khi sửa XML, fields, ACL):**
  ```bash
  docker compose stop web
  docker compose run --rm web odoo -d odoo_lab -u lab_equipment --stop-after-init --no-http
  docker compose up -d web
  ```
- **Lưu ý an toàn:** Không chạy `docker compose down -v` vì lệnh này sẽ xóa toàn bộ volume dữ liệu.

## 2. Quy trình Backup và Restore
1. Truy cập `http://localhost:8069/web/database/manager`.
2. Chọn **Backup** tại dòng `odoo_lab`, nhập Master Password, chọn định dạng **ZIP** (bao gồm cả PostgreSQL database và filestore).
3. Lưu file vào thư mục `backups/` trên máy cục bộ (không commit lên Git).
4. Để kiểm chứng bản sao lưu, chọn **Restore Database**, đặt tên mới (ví dụ: `odoo_restore_test`) và kiểm tra lại toàn bộ chứng từ.
