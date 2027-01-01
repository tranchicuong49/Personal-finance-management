# Thiết kế Cơ sở dữ liệu (Database Design) – LYM

**Dự án:** LYM (Hệ thống Quản lý Thu Chi Cá nhân)  
**Phiên bản:** 1.0 (Nâng cấp mở rộng từ v0: 4 bảng → 10 bảng, đáp ứng 44 Use Cases)  
**Hệ quản trị CSDL:** PostgreSQL (Quản lý schema qua SQLAlchemy + Alembic)

Tài liệu này mô tả chi tiết thiết kế cơ sở dữ liệu thống nhất cho phiên bản 1.0 mở rộng của hệ thống LYM, đảm bảo **tương thích ngược 100%** với dữ liệu v0, bảo vệ cô lập dữ liệu đa người dùng bằng **Composite Foreign Keys** và lưu trữ tiền tệ chính xác bằng `NUMERIC(15,2)`.

---

## 1. Danh sách 10 bảng dữ liệu

| STT | Tên bảng | Phiên bản | Nhiệm vụ chính |
| :-: | :--- | :---: | :--- |
| 1 | `users` | v0 *(mở rộng v1)* | Lưu thông tin định danh cố định (`username`, `email`), tên hiển thị (`full_name`) và bảo mật tài khoản |
| 2 | `refresh_tokens` | v0 | Lưu bản băm SHA-256 của Refresh Token phục vụ làm mới phiên & đăng xuất |
| 3 | `categories` | v0 *(mở rộng v1)* | Lưu danh mục thu/chi riêng của từng User (bổ sung `icon`, `color`) |
| 4 | `wallets` | **Mới v1** | Lưu danh sách ví / nguồn tiền của từng User (`UC-24` → `UC-27`) |
| 5 | `transactions` | v0 *(mở rộng v1)* | Lưu giao dịch thu/chi hằng ngày (bổ sung liên kết `wallet_id`, `recurring_id`) |
| 6 | `wallet_transfers` | **Mới v1** | Lưu lịch sử chuyển tiền nội bộ giữa các ví của cùng User (`UC-28`) |
| 7 | `budgets` | **Mới v1** | Lưu hạn mức ngân sách chi tiêu hằng tháng theo danh mục (`UC-29` → `UC-32`) |
| 8 | `recurring_transactions` | **Mới v1** | Lưu cấu hình và lịch chạy của các giao dịch định kỳ tự động (`UC-33` → `UC-36`) |
| 9 | `debts` | **Mới v1** | Lưu các khoản Đi vay (`borrow`) và Cho vay (`lend`) trong Sổ nợ (`UC-39` → `UC-44`) |
| 10 | `debt_payments` | **Mới v1** | Lưu lịch sử các đợt trả nợ / thu hồi nợ từng phần của từng khoản nợ (`UC-41`, `UC-43`) |

---

## 2. Thiết kế chi tiết từng bảng

### 2.1. Bảng `users`

Lưu thông tin tài khoản người dùng.

| Column | Data Type | Constraint | Mô tả |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PK`, `AUTO INCREMENT` | Mã người dùng |
| `username` | `VARCHAR(50)` | `NOT NULL`, `UNIQUE` | Tên tài khoản đăng nhập (cố định sau khi tạo) |
| `email` | `VARCHAR(255)` | `NOT NULL`, `UNIQUE` | Địa chỉ Email chuẩn hóa chữ thường (1 email 1 tài khoản, cố định) |
| `full_name` | `VARCHAR(100)` | `NOT NULL` | Tên hiển thị / Họ tên người dùng (mặc định theo `username` nếu bỏ trống) |
| `password_hash` | `VARCHAR(255)` | `NOT NULL` | Mật khẩu đã băm (Argon2) |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | Thời điểm tạo tài khoản |

---

### 2.2. Bảng `refresh_tokens`

Lưu bản băm của các Refresh Token phục vụ cơ chế xoay vòng (Token Rotation) qua HttpOnly Cookie và thu hồi phiên (`UC-03`, `UC-05`).

| Column | Data Type | Constraint | Mô tả |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PK`, `AUTO INCREMENT` | Mã bản ghi refresh token |
| `user_id` | `INTEGER` | `FK`, `NOT NULL`, `INDEX` | Chủ sở hữu (`users.id`, `ON DELETE CASCADE`) |
| `token_hash` | `VARCHAR(64)` | `NOT NULL`, `UNIQUE` | Bản băm SHA-256 của refresh token |
| `expires_at` | `TIMESTAMPTZ` | `NOT NULL` | Thời điểm hết hạn |
| `revoked_at` | `TIMESTAMPTZ` | `NULL` | Thời điểm bị thu hồi (`NULL` nếu còn hiệu lực) |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | Thời điểm cấp token |

---

### 2.3. Bảng `categories` *(Mở rộng nhẹ từ v0)*

Lưu danh mục thu nhập và chi tiêu riêng của từng người dùng.

| Column | Data Type | Constraint | Mô tả |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PK`, `AUTO INCREMENT` | Mã danh mục |
| `user_id` | `INTEGER` | `FK`, `NOT NULL` | Chủ sở hữu (`users.id`) |
| `name` | `VARCHAR(100)` | `NOT NULL` | Tên danh mục |
| `type` | `VARCHAR(10)` | `NOT NULL`, `CHECK` | `income` hoặc `expense` |
| `icon` | `VARCHAR(50)` | `NOT NULL`, `DEFAULT 'tag'` | *(Mới v1)* Mã định danh icon đại diện (15 danh mục mặc định có sẵn icon riêng, hỗ trợ chọn icon theo 8 nhóm) |
| `color` | `VARCHAR(20)` | `NULL` | *(Mới v1)* Mã màu HEX đại diện, VD `#4f46e5` (tùy chọn) |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | Thời điểm tạo |

**Ràng buộc:**
- `CHECK (type IN ('income', 'expense'))`
- `UNIQUE (user_id, name, type)`
- `UNIQUE (id, user_id, type)` — Đích tham chiếu cho các **Composite FK** từ `transactions`, `budgets`, `recurring_transactions`.

---

### 2.4. Bảng `wallets` *(Mới v1 – Nhóm 6)*

Lưu danh sách các ví / tài khoản nguồn tiền của người dùng.

| Column | Data Type | Constraint | Mô tả |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PK`, `AUTO INCREMENT` | Mã ví |
| `user_id` | `INTEGER` | `FK`, `NOT NULL`, `INDEX` | Chủ sở hữu (`users.id`) |
| `name` | `VARCHAR(100)` | `NOT NULL` | Tên ví (VD: Tiền mặt, Vietcombank, MoMo) |
| `type` | `VARCHAR(20)` | `NOT NULL`, `CHECK` | Loại ví: `cash`, `bank`, `ewallet`, `credit`, `other` |
| `initial_balance` | `NUMERIC(15,2)` | `NOT NULL`, `DEFAULT 0.00`, `CHECK >= 0` | Số dư ban đầu khi tạo ví |
| `icon` | `VARCHAR(50)` | `NULL` | Tên icon hiển thị |
| `color` | `VARCHAR(20)` | `NULL` | Mã màu hiển thị |
| `is_archived` | `BOOLEAN` | `NOT NULL`, `DEFAULT FALSE` | Trạng thái ẩn/ngừng sử dụng ví |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | Thời điểm tạo ví |

**Ràng buộc & Quy tắc tính số dư:**
- `CHECK (type IN ('cash', 'bank', 'ewallet', 'credit', 'other'))`
- `CHECK (initial_balance >= 0)`
- `UNIQUE (user_id, name)` — Không trùng tên ví trong cùng tài khoản.
- `UNIQUE (id, user_id)` — Đích tham chiếu **Composite FK** giúp ngăn chặn tuyệt đối việc gắn nhầm `wallet_id` của người dùng khác.
- **Công thức tính động `current_balance` (không lưu cứng để tránh lệch dữ liệu khi sửa/xóa giao dịch):**
  - `+ initial_balance`
  - `+ SUM(transactions.amount WHERE type = 'income') - SUM(transactions.amount WHERE type = 'expense')`
  - `+ SUM(wallet_transfers.amount WHERE to_wallet_id = wallet.id) - SUM(wallet_transfers.amount WHERE from_wallet_id = wallet.id)`
  - `+ SUM(debts.principal_amount WHERE type = 'borrow') - SUM(debts.principal_amount WHERE type = 'lend')` *(với các khoản nợ có gắn `wallet_id`)*
  - `+ SUM(debt_payments.amount của khoản 'lend') - SUM(debt_payments.amount của khoản 'borrow')` *(với các đợt thanh toán có gắn `wallet_id`)*

---

### 2.5. Bảng `transactions` *(Mở rộng nhẹ từ v0)*

Lưu toàn bộ giao dịch thu nhập và chi tiêu hằng ngày.

| Column | Data Type | Constraint | Mô tả |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PK`, `AUTO INCREMENT` | Mã giao dịch |
| `user_id` | `INTEGER` | `FK`, `NOT NULL`, `INDEX` | Chủ sở hữu (`users.id`) |
| `category_id` | `INTEGER` | `NOT NULL` | Danh mục thu/chi |
| `wallet_id` | `INTEGER` | `NULL`, `INDEX` | *(Mới v1)* Ví sử dụng (`NULL` tương thích ngược dữ liệu v0) |
| `recurring_id` | `INTEGER` | `FK`, `NULL` | *(Mới v1)* Mẫu định kỳ đã sinh ra giao dịch này (`ON DELETE SET NULL`) |
| `amount` | `NUMERIC(15,2)` | `NOT NULL`, `CHECK > 0` | Số tiền giao dịch |
| `type` | `VARCHAR(10)` | `NOT NULL`, `CHECK` | `income` hoặc `expense` |
| `description` | `TEXT` | `NULL` | Mô tả / ghi chú (phục vụ tìm kiếm từ khóa `ILIKE`) |
| `transaction_date` | `DATE` | `NOT NULL`, `INDEX` | Ngày giao dịch |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | Thời điểm ghi nhận |

**Ràng buộc:**
- `CHECK (amount > 0)` và `CHECK (type IN ('income', 'expense'))`
- Composite FK `(category_id, user_id, type)` → `categories(id, user_id, type)` `ON DELETE RESTRICT`
- Composite FK `(wallet_id, user_id)` → `wallets(id, user_id)` `ON DELETE RESTRICT` *(Trong PostgreSQL `MATCH SIMPLE`, khi `wallet_id IS NULL` ràng buộc được phép bỏ qua; khi có `wallet_id`, bắt buộc ví phải thuộc đúng `user_id`)*
- FK `recurring_id` → `recurring_transactions(id)` `ON DELETE SET NULL`

---

### 2.6. Bảng `wallet_transfers` *(Mới v1 – Nhóm 6: `UC-28`)*

Lưu các giao dịch chuyển tiền nội bộ giữa hai ví của cùng một người dùng.

| Column | Data Type | Constraint | Mô tả |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PK`, `AUTO INCREMENT` | Mã giao dịch chuyển ví |
| `user_id` | `INTEGER` | `FK`, `NOT NULL`, `INDEX` | Chủ sở hữu (`users.id`) |
| `from_wallet_id` | `INTEGER` | `NOT NULL` | Ví nguồn (trừ tiền) |
| `to_wallet_id` | `INTEGER` | `NOT NULL` | Ví đích (cộng tiền) |
| `amount` | `NUMERIC(15,2)` | `NOT NULL`, `CHECK > 0` | Số tiền chuyển |
| `description` | `TEXT` | `NULL` | Ghi chú chuyển khoản |
| `transfer_date` | `DATE` | `NOT NULL` | Ngày thực hiện chuyển |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | Thời điểm tạo |

**Ràng buộc:**
- `CHECK (amount > 0)`
- `CHECK (from_wallet_id <> to_wallet_id)` — Không cho phép chuyển tiền vào chính ví nguồn.
- Composite FK `(from_wallet_id, user_id)` → `wallets(id, user_id)` `ON DELETE RESTRICT`
- Composite FK `(to_wallet_id, user_id)` → `wallets(id, user_id)` `ON DELETE RESTRICT`

---

### 2.7. Bảng `budgets` *(Mới v1 – Nhóm 7: `UC-29` → `UC-32`)*

Lưu hạn mức ngân sách chi tiêu theo tháng cho từng danh mục chi tiêu.

| Column | Data Type | Constraint | Mô tả |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PK`, `AUTO INCREMENT` | Mã ngân sách |
| `user_id` | `INTEGER` | `FK`, `NOT NULL` | Chủ sở hữu (`users.id`) |
| `category_id` | `INTEGER` | `NOT NULL` | Danh mục chi tiêu áp dụng |
| `category_type` | `VARCHAR(10)` | `NOT NULL`, `DEFAULT 'expense'`, `CHECK` | Cố định `'expense'` để khóa Composite FK |
| `year` | `INTEGER` | `NOT NULL`, `CHECK (1900..2100)` | Năm áp dụng |
| `month` | `INTEGER` | `NOT NULL`, `CHECK (1..12)` | Tháng áp dụng (`1` → `12`) |
| `limit_amount` | `NUMERIC(15,2)` | `NOT NULL`, `CHECK > 0` | Số tiền hạn mức tối đa trong tháng |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | Thời điểm thiết lập |

**Ràng buộc:**
- `CHECK (category_type = 'expense')`
- `CHECK (limit_amount > 0)`
- `CHECK (month BETWEEN 1 AND 12)` và `CHECK (year BETWEEN 1900 AND 2100)`
- `UNIQUE (user_id, category_id, year, month)` — Mỗi danh mục chỉ có 1 hạn mức trong cùng tháng/năm.
- Composite FK `(category_id, user_id, category_type)` → `categories(id, user_id, type)` `ON DELETE RESTRICT` *(Ngăn chặn ngay ở tầng CSDL việc đặt ngân sách chi tiêu cho danh mục `income` hoặc danh mục của người khác)*.

---

### 2.8. Bảng `recurring_transactions` *(Mới v1 – Nhóm 8: `UC-33` → `UC-36`)*

Lưu cấu hình các mẫu giao dịch định kỳ tự động.

| Column | Data Type | Constraint | Mô tả |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PK`, `AUTO INCREMENT` | Mã mẫu định kỳ |
| `user_id` | `INTEGER` | `FK`, `NOT NULL`, `INDEX` | Chủ sở hữu (`users.id`) |
| `category_id` | `INTEGER` | `NOT NULL` | Danh mục thu/chi |
| `wallet_id` | `INTEGER` | `NULL` | Ví mặc định gắn với giao dịch sinh ra |
| `amount` | `NUMERIC(15,2)` | `NOT NULL`, `CHECK > 0` | Số tiền mỗi kỳ |
| `type` | `VARCHAR(10)` | `NOT NULL`, `CHECK` | `income` hoặc `expense` |
| `description` | `TEXT` | `NULL` | Mô tả mẫu giao dịch |
| `frequency` | `VARCHAR(10)` | `NOT NULL`, `CHECK` | Chu kỳ: `daily`, `weekly`, `monthly`, `yearly` |
| `start_date` | `DATE` | `NOT NULL` | Ngày bắt đầu áp dụng |
| `end_date` | `DATE` | `NULL` | Ngày kết thúc (`NULL` nếu lặp vô thời hạn) |
| `next_run_date` | `DATE` | `NOT NULL`, `INDEX` | Ngày dự kiến sinh giao dịch tiếp theo |
| `last_run_date` | `DATE` | `NULL` | Ngày gần nhất đã sinh giao dịch |
| `is_active` | `BOOLEAN` | `NOT NULL`, `DEFAULT TRUE` | Trạng thái đang chạy hay tạm dừng |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | Thời điểm tạo |

**Ràng buộc:**
- `CHECK (amount > 0)`
- `CHECK (type IN ('income', 'expense'))`
- `CHECK (frequency IN ('daily', 'weekly', 'monthly', 'yearly'))`
- `CHECK (end_date IS NULL OR end_date >= start_date)`
- Composite FK `(category_id, user_id, type)` → `categories(id, user_id, type)` `ON DELETE RESTRICT`
- Composite FK `(wallet_id, user_id)` → `wallets(id, user_id)` `ON DELETE RESTRICT`

---

### 2.9. Bảng `debts` *(Mới v1 – Nhóm 9: `UC-39` → `UC-44`)*

Lưu thông tin gốc của các khoản Đi vay (`borrow`) và Cho vay (`lend`).

| Column | Data Type | Constraint | Mô tả |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PK`, `AUTO INCREMENT` | Mã khoản nợ |
| `user_id` | `INTEGER` | `FK`, `NOT NULL`, `INDEX` | Chủ sở hữu (`users.id`) |
| `wallet_id` | `INTEGER` | `NULL` | Ví xuất tiền cho vay / nhận tiền đi vay ban đầu (tùy chọn) |
| `person_name` | `VARCHAR(100)` | `NOT NULL` | Tên người vay hoặc chủ nợ |
| `type` | `VARCHAR(10)` | `NOT NULL`, `CHECK` | `lend` (Cho vay / Phải thu) hoặc `borrow` (Đi vay / Phải trả) |
| `principal_amount` | `NUMERIC(15,2)` | `NOT NULL`, `CHECK > 0` | Số tiền nợ gốc ban đầu |
| `start_date` | `DATE` | `NOT NULL` | Ngày phát sinh khoản nợ |
| `due_date` | `DATE` | `NULL` | Hạn thanh toán dự kiến (`NULL` nếu không cố định hạn) |
| `description` | `TEXT` | `NULL` | Ghi chú chi tiết khoản nợ |
| `status` | `VARCHAR(15)` | `NOT NULL`, `DEFAULT 'ongoing'`, `CHECK` | `ongoing` (Đang nợ) hoặc `settled` (Đã tất toán) |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | Thời điểm tạo |

**Ràng buộc:**
- `CHECK (type IN ('lend', 'borrow'))`
- `CHECK (principal_amount > 0)`
- `CHECK (status IN ('ongoing', 'settled'))`
- `CHECK (due_date IS NULL OR due_date >= start_date)`
- `UNIQUE (id, user_id)` — Đích tham chiếu **Composite FK** cho bảng `debt_payments`.
- Composite FK `(wallet_id, user_id)` → `wallets(id, user_id)` `ON DELETE RESTRICT`

---

### 2.10. Bảng `debt_payments` *(Mới v1 – Nhóm 9: `UC-41`, `UC-43`)*

Lưu lịch sử từng đợt trả nợ hoặc thu hồi nợ của một khoản nợ trong bảng `debts`.

| Column | Data Type | Constraint | Mô tả |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PK`, `AUTO INCREMENT` | Mã đợt thanh toán nợ |
| `debt_id` | `INTEGER` | `NOT NULL`, `INDEX` | Khoản nợ được thanh toán |
| `user_id` | `INTEGER` | `FK`, `NOT NULL` | Chủ sở hữu (`users.id`) |
| `wallet_id` | `INTEGER` | `NULL` | Ví sử dụng để thu/trả nợ trong đợt này (tùy chọn) |
| `amount` | `NUMERIC(15,2)` | `NOT NULL`, `CHECK > 0` | Số tiền thanh toán trong đợt |
| `payment_date` | `DATE` | `NOT NULL` | Ngày thực hiện thanh toán |
| `note` | `TEXT` | `NULL` | Ghi chú đợt thanh toán |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT now()` | Thời điểm ghi nhận |

**Ràng buộc:**
- `CHECK (amount > 0)`
- Composite FK `(debt_id, user_id)` → `debts(id, user_id)` `ON DELETE CASCADE` *(Khi xóa khoản nợ nhập nhầm, toàn bộ đợt thanh toán con thuộc khoản nợ đó được xóa theo)*
- Composite FK `(wallet_id, user_id)` → `wallets(id, user_id)` `ON DELETE RESTRICT`

---

## 3. Tổng hợp khóa và ràng buộc toàn vẹn (Constraints Matrix)

| Bảng | Loại | Chi tiết ràng buộc | Hành vi khi xóa (`ON DELETE`) |
| :--- | :--- | :--- | :--- |
| `users` | `PK` / `UNIQUE` | `id` (PK), `UNIQUE(username)`, `UNIQUE(email)` | — |
| `refresh_tokens` | `FK` / `UNIQUE` | `user_id` → `users.id`; `UNIQUE(token_hash)` | `CASCADE` |
| `categories` | `FK` / `UNIQUE` | `user_id` → `users.id`; `UNIQUE(user_id, name, type)`; `UNIQUE(id, user_id, type)` | `RESTRICT` |
| `wallets` | `FK` / `UNIQUE` | `user_id` → `users.id`; `UNIQUE(user_id, name)`; `UNIQUE(id, user_id)` | `RESTRICT` |
| `transactions` | `Composite FK` | `(category_id, user_id, type)` → `categories(id, user_id, type)` | `RESTRICT` |
| `transactions` | `Composite FK` | `(wallet_id, user_id)` → `wallets(id, user_id)` | `RESTRICT` |
| `transactions` | `FK` | `recurring_id` → `recurring_transactions.id` | `SET NULL` |
| `wallet_transfers` | `Composite FK` | `(from_wallet_id, user_id)` & `(to_wallet_id, user_id)` → `wallets(id, user_id)` | `RESTRICT` |
| `budgets` | `Composite FK` | `(category_id, user_id, category_type)` → `categories(id, user_id, type)` | `RESTRICT` |
| `budgets` | `UNIQUE` | `UNIQUE(user_id, category_id, year, month)` | — |
| `recurring_transactions` | `Composite FK` | `(category_id, user_id, type)` → `categories`; `(wallet_id, user_id)` → `wallets` | `RESTRICT` |
| `debts` | `Composite FK` | `(wallet_id, user_id)` → `wallets(id, user_id)`; `UNIQUE(id, user_id)` | `RESTRICT` |
| `debt_payments` | `Composite FK` | `(debt_id, user_id)` → `debts(id, user_id)` | `CASCADE` |
| `debt_payments` | `Composite FK` | `(wallet_id, user_id)` → `wallets(id, user_id)` | `RESTRICT` |

---

## 4. Sơ đồ Thực thể Liên kết (ERD – 10 Bảng v1.0)

```mermaid
erDiagram
    users ||--o{ refresh_tokens : "phiên đăng nhập"
    users ||--o{ categories : "sở hữu"
    users ||--o{ wallets : "sở hữu"
    users ||--o{ transactions : "ghi nhận"
    users ||--o{ wallet_transfers : "chuyển ví"
    users ||--o{ budgets : "lập ngân sách"
    users ||--o{ recurring_transactions : "đặt lịch định kỳ"
    users ||--o{ debts : "quản lý nợ"
    users ||--o{ debt_payments : "thanh toán nợ"

    categories ||--o{ transactions : "phân loại (Composite FK)"
    categories ||--o{ budgets : "áp hạn mức chi (Composite FK)"
    categories ||--o{ recurring_transactions : "phân loại mẫu (Composite FK)"

    wallets |o--o{ transactions : "nguồn tiền (Composite FK)"
    wallets ||--o{ wallet_transfers : "ví nguồn / ví đích"
    wallets |o--o{ recurring_transactions : "ví mặc định"
    wallets |o--o{ debts : "ví giải ngân / nhận vay"
    wallets |o--o{ debt_payments : "ví thu / trả nợ"

    recurring_transactions |o--o{ transactions : "sinh tự động (SET NULL)"
    debts ||--o{ debt_payments : "lịch sử trả góp (CASCADE)"

    users {
        INTEGER id PK
        VARCHAR username UK
        VARCHAR email UK
        VARCHAR full_name
        VARCHAR password_hash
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

    categories {
        INTEGER id PK
        INTEGER user_id FK
        VARCHAR name
        VARCHAR type
        VARCHAR icon
        VARCHAR color
        TIMESTAMPTZ created_at
    }

    wallets {
        INTEGER id PK
        INTEGER user_id FK
        VARCHAR name
        VARCHAR type
        NUMERIC initial_balance
        VARCHAR icon
        VARCHAR color
        BOOLEAN is_archived
        TIMESTAMPTZ created_at
    }

    transactions {
        INTEGER id PK
        INTEGER user_id FK
        INTEGER category_id FK
        INTEGER wallet_id FK
        INTEGER recurring_id FK
        NUMERIC amount
        VARCHAR type
        TEXT description
        DATE transaction_date
        TIMESTAMPTZ created_at
    }

    wallet_transfers {
        INTEGER id PK
        INTEGER user_id FK
        INTEGER from_wallet_id FK
        INTEGER to_wallet_id FK
        NUMERIC amount
        TEXT description
        DATE transfer_date
        TIMESTAMPTZ created_at
    }

    budgets {
        INTEGER id PK
        INTEGER user_id FK
        INTEGER category_id FK
        VARCHAR category_type
        INTEGER year
        INTEGER month
        NUMERIC limit_amount
        TIMESTAMPTZ created_at
    }

    recurring_transactions {
        INTEGER id PK
        INTEGER user_id FK
        INTEGER category_id FK
        INTEGER wallet_id FK
        NUMERIC amount
        VARCHAR type
        TEXT description
        VARCHAR frequency
        DATE start_date
        DATE end_date
        DATE next_run_date
        DATE last_run_date
        BOOLEAN is_active
        TIMESTAMPTZ created_at
    }

    debts {
        INTEGER id PK
        INTEGER user_id FK
        INTEGER wallet_id FK
        VARCHAR person_name
        VARCHAR type
        NUMERIC principal_amount
        DATE start_date
        DATE due_date
        TEXT description
        VARCHAR status
        TIMESTAMPTZ created_at
    }

    debt_payments {
        INTEGER id PK
        INTEGER debt_id FK
        INTEGER user_id FK
        INTEGER wallet_id FK
        NUMERIC amount
        DATE payment_date
        TEXT note
        TIMESTAMPTZ created_at
    }
```

---

## 5. Chiến lược Migration Alembic an toàn (Từ v0 → v1)

Để không làm gián đoạn hệ thống và bộ kiểm thử hiện có, các migration Alembic từ v0 sang v1 được thiết kế theo thứ tự phụ thuộc sau:

1. **Đợt 1 – Ngân sách & Mở rộng Danh mục:**
   - `ALTER TABLE categories` thêm cột `icon` (`NULL`) và `color` (`NULL`).
   - `CREATE TABLE budgets` với Composite FK tham chiếu `categories(id, user_id, type)`.
2. **Đợt 2 – Đa Ví & Chuyển tiền nội bộ:**
   - `CREATE TABLE wallets` với `UNIQUE (id, user_id)`.
   - `CREATE TABLE wallet_transfers` với 2 Composite FK tham chiếu `wallets(id, user_id)`.
   - `ALTER TABLE transactions` thêm cột `wallet_id` (`NULL`) và Composite FK `(wallet_id, user_id)` → `wallets(id, user_id)`.
3. **Đợt 3 – Sổ nợ & Trả góp:**
   - `CREATE TABLE debts` (có `UNIQUE (id, user_id)` và Composite FK tới `wallets`).
   - `CREATE TABLE debt_payments` (có Composite FK tới `debts` và `wallets`).
4. **Đợt 4 – Giao dịch định kỳ:**
   - `CREATE TABLE recurring_transactions` (tham chiếu `categories` và `wallets`).
   - `ALTER TABLE transactions` thêm cột `recurring_id` (`NULL`, `ON DELETE SET NULL`).

---

## 6. Những quyết định thiết kế đã chốt cho phiên bản v1.0

| Nội dung | Quyết định thiết kế |
| :--- | :--- |
| **Tổng số bảng** | **10 bảng** (4 bảng gốc v0 + 6 bảng nghiệp vụ mới v1) |
| **Tương thích ngược v0** | `wallet_id`, `recurring_id`, `icon`, `color` đều cho phép `NULL` để không phá vỡ dữ liệu và 23 UC cũ |
| **Bảo vệ quyền sở hữu chéo** | Sử dụng **Composite Foreign Key** chứa `user_id` trên mọi bảng con (`transactions`, `budgets`, `wallet_transfers`, `recurring_transactions`, `debts`, `debt_payments`) |
| **Số dư Ví (`current_balance`)** | Tính toán động (Dynamic SQL Aggregation) thay vì lưu cột số dư tĩnh, triệt tiêu hoàn toàn nguy cơ lệch số dư khi sửa/xóa giao dịch |
| **Chuyển tiền nội bộ & Sổ nợ** | Lưu ở bảng riêng (`wallet_transfers`, `debts`, `debt_payments`), phản ánh đúng biến động số dư Ví nhưng không cộng lẫn vào thống kê Thu/Chi tiêu dùng |
| **Ngân sách (`budgets`)** | Ràng buộc cứng `category_type = 'expense'` qua Composite FK để chỉ áp dụng hạn mức cho danh mục chi tiêu |
| **Xóa danh mục / xóa ví** | Giữ nguyên tắc `ON DELETE RESTRICT` để bảo vệ lịch sử tài chính; cung cấp `is_archived` trên `wallets` để ẩn ví ngừng dùng |
| **Độ chính xác tiền tệ** | Tất cả các cột số tiền đều dùng `NUMERIC(15,2)` và kiểm tra `> 0` (riêng `initial_balance >= 0`) |
