# Tài liệu Thiết kế Hệ thống (SWD)

## 1. Kiến trúc triển khai Docker
- **Service `web` (`odoo:19.0`):** Cổng `127.0.0.1:8069`, mount thư mục `./addons` vào `/mnt/extra-addons` và `./config/odoo.conf` (chế độ chỉ đọc `:ro`).
- **Service `db` (`postgres:15`):** Giao tiếp nội bộ qua hostname `db:5432`, không mở cổng ra mạng ngoài.
- **Persistent Volumes:** `db_data` lưu trữ dữ liệu PostgreSQL; `odoo_data` lưu trữ filestore và tệp đính kèm.

## 2. Thiết kế dữ liệu Custom Addons
- **`lab.equipment.category`:** Trường `name` (Char, Unique), `active` (Boolean), `equipment_ids` (One2many).
- **`lab.equipment`:** Trường `code` (Char, Unique, Index), `name` (Char), `category_id` (Many2one), `purchase_date` (Date), `quantity` (Integer, Check > 0), `unit_price` (Monetary, Check >= 0), `total_value` (Monetary, Computed & Stored), `state` (Selection), `active` (Boolean).
- **`sale.order` (Kế thừa `_inherit`):** Mở rộng thêm cột `lab_project_code` (Char, `copy=False`, `index=True`), kế thừa view `sale.view_order_form` bằng XPath.
