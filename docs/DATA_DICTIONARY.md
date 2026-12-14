# Từ điển Dữ liệu Danh mục (Data Dictionary)

## 1. Danh mục Sản phẩm Mẫu
| Mã nội bộ | Tên sản phẩm | Loại | Theo dõi tồn kho | Giá mua (VND) | Giá bán (VND) |
| :--- | :--- | :--- | :--- | :---: | :---: |
| `P001` | Chuột USB | Goods | Có (`Track Inventory`) | 100,000 | 150,000 |
| `P002` | Bàn phím USB | Goods | Có (`Track Inventory`) | 200,000 | 300,000 |
| `KIT-01` | Bộ bàn phím và chuột | Goods | Có (`Track Inventory`) | 0 (BOM) | 430,000 |
| `SV001` | Dịch vụ lắp đặt | Service | Không | 0 | 100,000 |

## 2. Danh mục Đối tác Mẫu
| Mã tham chiếu (`ref`) | Tên đối tác | Vai trò |
| :--- | :--- | :--- |
| `CUS001` | Công ty Khách hàng ABC | Khách hàng (Customer) |
| `SUP001` | Nhà cung cấp XYZ | Nhà cung cấp (Vendor) |

## 3. Danh mục Thiết bị Mặc định (`lab_equipment`)
- `lab_equipment.category_computer`: Computers
- `lab_equipment.category_network`: Network Devices
- `lab_equipment.category_accessories`: Accessories
