# Đặc tả Yêu cầu Phần mềm (SRS)

## 1. Phạm vi hệ thống
Xây dựng hệ thống ERP nội bộ trên Odoo 19.0 Community cho doanh nghiệp thương mại & sản xuất vừa và nhỏ (`ABC Trading & Manufacturing`), bao gồm quy trình liên thông chuẩn (CRM, Sales, Purchase, Inventory, Invoicing) và 2 custom addons.

## 2. Yêu cầu chức năng Custom Addon

### 2.1. Module `lab_equipment` (Quản lý thiết bị CNTT)
- **REQ-01:** Cho phép khai báo nhóm thiết bị (`lab.equipment.category`) và danh mục thiết bị (`lab.equipment`) với mã thiết bị (`code`) duy nhất.
- **REQ-02:** Mỗi thiết bị thuộc về một nhóm bắt buộc (`ondelete='restrict'`), lưu trữ tên, ngày mua, số lượng và đơn giá theo đơn vị tiền tệ VND.
- **REQ-03:** Hệ thống tự động tính `total_value = quantity * unit_price`. Ràng buộc dữ liệu: `quantity > 0` và `unit_price >= 0`.
- **REQ-04:** Quản lý 3 trạng thái thiết bị (`Available`, `In Use`, `Maintenance`); hỗ trợ tìm kiếm, lọc theo trạng thái/lưu trữ và nhóm theo category/status.
- **REQ-05:** Phân quyền: Nhân viên nội bộ (`base.group_user`) được phép Đọc, Thêm, Sửa và Lưu trữ (`active=False`), không được phép Xóa (`perm_unlink=0`). Người dùng Portal không có quyền truy cập.

### 2.2. Module `lab_sale_extension` (Mở rộng đơn bán hàng)
- **REQ-06:** Bổ sung trường `lab_project_code` (Internal Project Code) vào model `sale.order` và hiển thị ngay bên dưới trường khách hàng (`partner_id`) trên form báo giá/đơn bán hàng. Không tự động sao chép mã khi nhân bản đơn (`copy=False`).
