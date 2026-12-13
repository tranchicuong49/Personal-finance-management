# Thiết kế Cơ sở dữ liệu (Database Design) – PFMS

**Dự án:** Personal Finance Management System (PFMS)  
**Phiên bản:** 1.0  
**Hệ quản trị CSDL:** PostgreSQL

Tài liệu này tổng hợp toàn bộ thiết kế cơ sở dữ liệu thống nhất cho phiên bản 1.0 của hệ thống PFMS.

---

## 1. Danh sách bảng

Trong phiên bản 1.0, cơ sở dữ liệu gồm **4 bảng**:

| Bảng | Nhiệm vụ |
| :--- | :--- |
| `users` | Lưu thông tin tài khoản người dùng |
| `refresh_tokens` | Lưu bản băm Refresh Token phục vụ làm mới phiên và đăng xuất (UC-03) |
| `categories` | Lưu danh mục thu, chi riêng của từng User |
| `transactions` | Lưu các giao dịch thu, chi |

> **Lưu ý phạm vi:** Không tạo bảng `budgets` và `wallets` trong phiên bản 1.0 (dành cho phiên bản 2.0).

---

## 2. Thiết kế chi tiết từng bảng

### 2.1. Bảng `users`

Lưu thông tin tài khoản người dùng.

| Column | Data Type | Constraint | Mô tả |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PK`, `AUTO INCREMENT` | Mã người dùng |
| `username` | `VARCHAR(50)` | `NOT NULL`, `UNIQUE` | Tên đăng nhập |
| `email` | `VARCHAR(255)` | `NOT NULL`, `UNIQUE` | Email |
| `password_hash` | `VARCHAR(255)` | `NOT NULL` | Mật khẩu đã băm |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL` | Thời điểm tạo tài khoản |

**Quy tắc:**
- Đăng nhập bằng `username` hoặc `email` và `password`.
- `username` và `email` không được trùng.
- Không lưu mật khẩu dạng văn bản thuần.
- Phiên bản 1.0 chỉ cho phép cập nhật `username` trong Profile.

---

### 2.2. Bảng `categories`

Lưu danh mục thu, chi do từng người dùng tự tạo.

| Column | Data Type | Constraint | Mô tả |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PK`, `AUTO INCREMENT` | Mã danh mục |
| `user_id` | `INTEGER` | `FK`, `NOT NULL` | Chủ sở hữu |
| `name` | `VARCHAR(100)` | `NOT NULL` | Tên danh mục |
| `type` | `VARCHAR(10)` | `NOT NULL`, `CHECK` | Loại danh mục |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL` | Thời điểm tạo |

**Các ràng buộc:**
- `type` chỉ nhận `income` hoặc `expense`.
- `user_id` tham chiếu `users.id`.
- `UNIQUE (user_id, name, type)`.
- `UNIQUE (id, user_id, type)` để phục vụ Composite Foreign Key từ bảng `transactions`.

**Quy tắc:**
- Mỗi người dùng tự tạo danh mục riêng.
- Hai người dùng khác nhau có thể có danh mục trùng tên.
- Cho phép đổi tên danh mục.
- Không cho đổi loại danh mục nếu đã có giao dịch sử dụng.
- Không cho xóa danh mục đang được sử dụng.

---

### 2.3. Bảng `transactions`

Lưu toàn bộ giao dịch thu và chi của người dùng.

| Column | Data Type | Constraint | Mô tả |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PK`, `AUTO INCREMENT` | Mã giao dịch |
| `user_id` | `INTEGER` | `FK`, `NOT NULL` | Chủ sở hữu |
| `category_id` | `INTEGER` | `FK`, `NOT NULL` | Danh mục |
| `amount` | `NUMERIC(15,2)` | `NOT NULL`, `CHECK > 0` | Số tiền |
| `type` | `VARCHAR(10)` | `NOT NULL`, `CHECK` | Loại giao dịch |
| `description` | `TEXT` | `NULL` | Mô tả |
| `transaction_date` | `DATE` | `NOT NULL` | Ngày giao dịch |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL` | Thời điểm tạo |

**Các ràng buộc:**
- `user_id` tham chiếu `users.id`.
- `category_id` bắt buộc có giá trị (`NOT NULL`).
- `amount` phải lớn hơn `0`.
- `type` chỉ nhận `income` hoặc `expense`.
- Composite FK `(category_id, user_id, type)` tham chiếu `categories(id, user_id, type)`.

**Quy tắc:**
- Giao dịch bắt buộc có danh mục.
- Danh mục phải thuộc về người dùng hiện tại.
- Loại danh mục phải khớp loại giao dịch.
- Cho phép nhập ngày trong quá khứ, hiện tại và tương lai.
- Xóa giao dịch là xóa vĩnh viễn (`Hard Delete`).

---

### 2.4. Bảng `refresh_tokens`

Lưu bản băm của các Refresh Token đã cấp cho người dùng để hỗ trợ làm mới Access Token qua HttpOnly cookie và thu hồi phiên khi đăng xuất (`UC-03`) hoặc đổi mật khẩu (`UC-05`).

| Column | Data Type | Constraint | Mô tả |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PK`, `AUTO INCREMENT` | Mã bản ghi refresh token |
| `user_id` | `INTEGER` | `FK`, `NOT NULL`, `INDEX` | Người dùng sở hữu (`ON DELETE CASCADE`) |
| `token_hash` | `VARCHAR(64)` | `NOT NULL`, `UNIQUE` | Bản băm SHA-256 của refresh token |
| `expires_at` | `TIMESTAMPTZ` | `NOT NULL` | Thời điểm hết hạn |
| `revoked_at` | `TIMESTAMPTZ` | `NULL` | Thời điểm bị thu hồi (`NULL` nếu còn hiệu lực) |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL` | Thời điểm cấp token |

---

## 3. Tổng hợp tất cả khóa và ràng buộc

| Bảng | Loại | Ràng buộc |
| :--- | :--- | :--- |
| `users` | `PK` | `id` |
| `users` | `UNIQUE` | `username` |
| `users` | `UNIQUE` | `email` |
| `categories` | `PK` | `id` |
| `categories` | `FK` | `user_id` → `users.id` |
| `categories` | `UNIQUE` | `(user_id, name, type)` |
| `categories` | `UNIQUE` | `(id, user_id, type)` |
| `categories` | `CHECK` | `type IN ('income', 'expense')` |
| `transactions` | `PK` | `id` |
| `transactions` | `FK` | `user_id` → `users.id` |
| `transactions` | `Composite FK` | `(category_id, user_id, type)` → `categories(id, user_id, type)` |
| `transactions` | `CHECK` | `amount > 0` |
| `transactions` | `CHECK` | `type IN ('income', 'expense')` |
| `refresh_tokens` | `PK` | `id` |
| `refresh_tokens` | `FK` | `user_id` → `users.id` (`ON DELETE CASCADE`) |
| `refresh_tokens` | `UNIQUE` | `token_hash` |

> Với các khóa ngoại liên quan đến danh mục, sử dụng **`ON DELETE RESTRICT`** để ngăn xóa danh mục đang có giao dịch tham chiếu.

---

## 4. Sơ đồ quan hệ & Luồng dữ liệu của hệ thống

### 4.1. Sơ đồ thực thể liên kết (ERD)

```mermaid
erDiagram
    users ||--o{ categories : "sở hữu"
    users ||--o{ transactions : "thực hiện"
    users ||--o{ refresh_tokens : "phiên đăng nhập"
    categories ||--o{ transactions : "phân loại (Composite FK)"

    users {
        INTEGER id PK
        VARCHAR username UK
        VARCHAR email UK
        VARCHAR password_hash
        TIMESTAMPTZ created_at
    }

    categories {
        INTEGER id PK
        INTEGER user_id FK
        VARCHAR name
        VARCHAR type
        TIMESTAMPTZ created_at
    }

    transactions {
        INTEGER id PK
        INTEGER user_id FK
        INTEGER category_id FK
        NUMERIC amount
        VARCHAR type
        TEXT description
        DATE transaction_date
        TIMESTAMPTZ created_at
    }

    refresh_tokens {
        INTEGER id PK
        INTEGER user_id FK
        VARCHAR token_hash UK
        TIMESTAMPTZ expires_at
        TIMESTAMPTZ revoked_at
        TIMESTAMPTZ created_at
    }
```

### 4.2. Luồng dữ liệu của hệ thống

```mermaid
flowchart LR
    A["User đăng ký"] --> B[("users")]
    B --> C["User đăng nhập"]
    C --> D["Nhận JWT"]
    D --> E["Tạo Category"]
    E --> F[("categories")]
    F --> G["Tạo Transaction"]
    G --> H{"Kiểm tra quyền sở hữu"}
    H --> I{"Kiểm tra loại Category"}
    I --> J[("transactions")]
    J --> K["Financial Statistics"]
```

**Ví dụ một tình huống thực tế:**
1. Người dùng đăng ký tài khoản.
2. Đăng nhập và nhận JWT.
3. Tạo danh mục **Lương** – `income`.
4. Tạo danh mục **Ăn uống** – `expense`.
5. Tạo giao dịch thu **15 triệu** thuộc danh mục **Lương**.
6. Tạo giao dịch chi **2 triệu** thuộc danh mục **Ăn uống**.
7. Hệ thống tính tổng thu, tổng chi và số dư.

---

## 5. Những quyết định thiết kế đã chốt

| Nội dung | Quyết định |
| :--- | :--- |
| Số bảng | 4 (`users`, `refresh_tokens`, `categories`, `transactions`) |
| Cơ chế phiên & Logout | Access Token ngắn hạn + Refresh Token trong HttpOnly cookie (Rotation & Revoke) |
| Danh mục | Mỗi User tự tạo |
| Đăng nhập | `username` hoặc `email` |
| Giao dịch | Bắt buộc có Category |
| Transaction Type | Lưu ở cả hai bảng (`categories` và `transactions`) |
| Ngày giao dịch tương lai | Cho phép |
| Xóa giao dịch | Hard Delete |
| Xóa Category đang sử dụng | Không cho phép (`ON DELETE RESTRICT`) |
| Đổi tên Category | Cho phép |
| Đổi loại Category đang sử dụng | Không cho phép |
| Bảo vệ quyền sở hữu | Backend + Composite FK |
| Budget | Để phiên bản 2.0 |
| Multiple Wallets | Để phiên bản 2.0 |
