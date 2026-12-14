# Odoo 19.0 Community ERP Lab (`odoo-lab`)

Dự án triển khai hệ thống Odoo 19.0 Community trên Docker Compose và phát triển các custom addons quản lý nghiệp vụ doanh nghiệp.

## 1. Thông tin kỹ thuật
- **Odoo Edition:** Odoo 19.0 Community (`odoo:19.0`)
- **Database:** PostgreSQL 15 (`postgres:15`)
- **Công cụ:** Docker Desktop, Git, VS Code

## 2. Hướng dẫn khởi chạy cho thành viên mới
1. **Clone repository:**
   ```bash
   git clone <URL_REPO_CUA_NHOM>
   cd odoo-lab
   ```
2. **Tạo file cấu hình cục bộ (tuyệt đối không commit lên Git):**
   ```bash
   cp .env.example .env
   cp config/odoo.conf.example config/odoo.conf
   ```
   Mở `.env` và `config/odoo.conf`, thay thế các chuỗi `REPLACE_WITH_...` bằng mật khẩu ngẫu nhiên của riêng bạn.
3. **Khởi động hệ thống:**
   ```bash
   docker compose up -d
   ```
4. **Truy cập trình duyệt:** `http://localhost:8069`
   - Tạo database tên `odoo_lab` (Master Password lấy từ `admin_passwd` trong `config/odoo.conf`, Country: `Vietnam`, bỏ chọn Demo Data).
   - Cài đặt các ứng dụng chuẩn: `Sales`, `Purchase`, `Inventory`, `Invoicing`, `CRM`, `Contacts`.
   - Kích hoạt **Developer Mode** trong `Settings` $\rightarrow$ `Apps` $\rightarrow$ `Update Apps List` $\rightarrow$ Cài đặt **Lab Equipment** và **Lab Sales Extension**.

## 3. Quy tắc Git của nhóm
- **Không commit:** `.env`, `config/odoo.conf`, thư mục `backups/`, dữ liệu thật hoặc file dump SQL/ZIP.
- **Quy trình phát triển:** Tạo nhánh riêng theo mã yêu cầu (`feat/REQ-01-...`), tạo Pull Request và đính kèm minh chứng test (`test evidence`) trước khi merge vào `main`.
