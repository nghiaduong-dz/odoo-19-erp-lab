# Ma trận Phân quyền Hệ thống (Role Matrix)

## 1. Phân quyền Ứng dụng Chuẩn
| Vai trò | Loại User | Sales / CRM | Purchase | Inventory | Invoicing | Settings / Admin |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **ERP Administrator** | Internal User | Toàn quyền | Toàn quyền | Toàn quyền | Toàn quyền | Toàn quyền |
| **Salesperson** | Internal User | User / All Docs | Không | Chỉ xem | Không | Không |
| **Purchase Officer** | Internal User | Không | User | Chỉ xem | Không | Không |
| **Warehouse Operator** | Internal User | Không | Không | User | Không | Không |
| **Finance Officer** | Internal User | Chỉ xem | Chỉ xem | Không | Billing / Accountant | Không |

## 2. Phân quyền Custom Addon (`ir.model.access.csv`)
| Model | Nhóm quyền | Read | Write | Create | Unlink (Xóa) |
| :--- | :--- | :---: | :---: | :---: | :---: |
| `lab.equipment.category` | `base.group_user` | 1 | 1 | 1 | 0 |
| `lab.equipment` | `base.group_user` | 1 | 1 | 1 | 0 |
| `lab.equipment` | `base.group_portal` | 0 | 0 | 0 | 0 |
