# Đặc tả Use Case – Hệ thống Quản lý Thu Chi Cá nhân (LYM)

**Phiên bản:** 1.0 (Nâng cấp mở rộng từ v0: 23 UC → 44 UC)  
**Phạm vi:** Backend RESTful API (FastAPI + PostgreSQL)

Tài liệu này tổng hợp và mô tả chi tiết các tác nhân (Actor), quyền hạn, giới hạn, sơ đồ phân rã, quy tắc nghiệp vụ (Business Rules) và danh sách **44 Use Case** thuộc **9 nhóm chức năng** của hệ thống **LYM** phiên bản 1.0:
- **Nền tảng cốt lõi (v0 – 23 UC: `UC-01` → `UC-23`):** Xác thực, Hồ sơ cá nhân, Danh mục, Giao dịch thu chi và Thống kê cơ bản.
- **Mở rộng nâng cao (v1 – 21 UC: `UC-24` → `UC-44`):** Quản lý Đa Ví & Chuyển tiền nội bộ, Ngân sách & Cảnh báo chi tiêu, Giao dịch định kỳ tự động, Xuất báo cáo CSV & Phân tích xu hướng dòng tiền, và Quản lý Sổ nợ (Đi vay / Cho vay).

---

## 1. Actor và Quyền hạn

Hệ thống phục vụ người dùng cá nhân, được phân tách thành 2 trạng thái tương tác trong vòng đời phiên làm việc là **Guest** và **User**:

| Actor | Mô tả |
| :--- | :--- |
| **Guest** | Người dùng chưa đăng nhập hoặc chưa có tài khoản trên hệ thống |
| **User** | Người dùng đã đăng ký tài khoản và xác thực thành công bằng JWT |

> **Lưu ý:** `Guest` và `User` là hai trạng thái tương tác khác nhau trong vòng đời sử dụng hệ thống, không phải hai loại tài khoản phân quyền khác nhau.

---

### 1.1. Guest – Khách

**Mô tả:** Người dùng truy cập hệ thống ở trạng thái chưa xác thực (chưa gửi kèm hoặc chưa có Access Token hợp lệ).

**Quyền hạn:**
- Đăng ký tài khoản mới trên hệ thống (hệ thống tự khởi tạo bộ danh mục thu/chi mẫu ban đầu).
- Đăng nhập bằng `username` hoặc `email` để nhận JWT Access Token và Refresh Token (HttpOnly Cookie).
- Truy cập các endpoint công khai (`/`, `/health`, Swagger UI `/docs`).

**Giới hạn:**
- Không được phép xem hoặc chỉnh sửa hồ sơ cá nhân.
- Không được phép truy cập hay thao tác trên danh mục, ví tiền, giao dịch, ngân sách, lịch định kỳ, sổ nợ hoặc thống kê tài chính.

**Danh sách Use Case áp dụng:**
- `UC-01`: Register (Đăng ký tài khoản)
- `UC-02`: Login (Đăng nhập)

**Kết quả mong đợi:**  
Guest khởi tạo tài khoản mới hoặc đăng nhập thành công để chuyển sang trạng thái **User** đã xác thực.

---

### 1.2. User – Người dùng đã đăng nhập

**Mô tả:** Người dùng đã đăng nhập thành công và sở hữu JWT hợp lệ để gửi kèm trong mỗi yêu cầu tới API.

**Quyền hạn:**
- Xem, cập nhật hồ sơ cá nhân và đổi mật khẩu đăng nhập.
- Quản lý danh mục thu nhập/chi tiêu (bao gồm `icon` và `color`).
- Quản lý đa ví/nguồn tiền (Tiền mặt, Ngân hàng, Ví điện tử...) và chuyển tiền nội bộ giữa các ví.
- Ghi nhận, chỉnh sửa, xóa, tìm kiếm theo từ khóa/khoảng tiền, lọc và xuất file CSV lịch sử giao dịch.
- Thiết lập hạn mức ngân sách chi tiêu hằng tháng và theo dõi cảnh báo vượt ngưỡng.
- Thiết lập các mẫu giao dịch định kỳ tự động (hằng ngày, tuần, tháng, năm).
- Quản lý sổ nợ cá nhân (khoản cho vay, khoản đi vay) và ghi nhận lịch sử trả nợ từng đợt.
- Xem báo cáo tổng thu, tổng chi, số dư, tỷ trọng danh mục và biểu đồ xu hướng dòng tiền kèm so sánh kỳ trước.
- Đăng xuất và thu hồi phiên làm việc hiện tại.

**Giới hạn & Ràng buộc nghiệp vụ cốt lõi:**
- **Cô lập dữ liệu tuyệt đối:** Chỉ được phép xem và thao tác trên dữ liệu thuộc quyền sở hữu của chính tài khoản mình (`user_id`); nghiêm cấm truy cập hay tham chiếu chéo tài nguyên của User khác.
- **Toàn vẹn tham chiếu khi xóa:** Không được xóa Danh mục hoặc Ví đang có giao dịch, chuyển khoản, ngân sách, mẫu định kỳ hoặc khoản nợ tham chiếu đến (`ON DELETE RESTRICT`).
- **Tách bạch dòng tiền tiêu dùng và luân chuyển vốn:** Chuyển tiền nội bộ giữa các ví (`UC-28`) và giao dịch Đi vay / Cho vay / Trả nợ (`UC-39` → `UC-43`) làm thay đổi số dư thực tế của Ví nhưng **không tính gộp vào Tổng Thu nhập hay Tổng Chi tiêu tiêu dùng** để đảm bảo số liệu thống kê chính xác.

**Danh sách Use Case áp dụng:**
- Từ `UC-03` đến `UC-44`.

---

## 2. Phân nhóm Use Case và Kết quả đạt được

Tổng cộng **44 Use Case** được tổ chức thành **9 nhóm chức năng** tương ứng với các module của Backend:

---

### Nhóm 1 – Authentication (`UC-01` → `UC-05`)

Nhóm chức năng xác thực danh tính, cấp phát/làm mới token và bảo vệ tài nguyên riêng tư của người dùng.

| Mã UC | Tên Use Case | Mô tả ngắn gọn |
| :--- | :--- | :--- |
| **UC-01** | Register | Guest cung cấp `email` (mỗi email duy nhất 1 tài khoản), `username`, `password` và tùy chọn `full_name` để tạo tài khoản mới (kèm tự động tạo danh mục thu/chi mặc định) |
| **UC-02** | Login | Guest xác thực thông tin đăng nhập để nhận JWT Access Token và Refresh Token (HttpOnly Cookie) |
| **UC-03** | Logout | User đăng xuất, hệ thống thu hồi Refresh Token hiện tại và xóa cookie phiên |
| **UC-04** | Get Current User | Hệ thống giải mã JWT để xác định và trả về thông tin người dùng đang đăng nhập |
| **UC-05** | Change Password | User nhập mật khẩu hiện tại và mật khẩu mới để cập nhật bảo mật và thu hồi các phiên cũ |

---

### Nhóm 2 – User Profile (`UC-22` → `UC-23`)

Nhóm chức năng quản lý thông tin hồ sơ tài khoản cá nhân.

| Mã UC | Tên Use Case | Mô tả ngắn gọn |
| :--- | :--- | :--- |
| **UC-22** | View Profile | User xem thông tin chi tiết hồ sơ cá nhân hiện tại (`email`, `username`, `full_name`, `created_at`) |
| **UC-23** | Update Profile | User chỉnh sửa tên hiển thị / họ tên (`full_name`); `username` và `email` cố định vĩnh viễn sau khi đăng ký |

---

### Nhóm 3 – Category Management (`UC-06` → `UC-10`)

Nhóm chức năng định nghĩa hệ thống danh mục thu nhập và chi tiêu cá nhân hóa.

| Mã UC | Tên Use Case | Mô tả ngắn gọn |
| :--- | :--- | :--- |
| **UC-06** | Create Category | User tạo mới một danh mục thuộc loại `income` hoặc `expense` (hỗ trợ tùy chọn `icon`, `color`) |
| **UC-07** | Get Categories | User lấy danh sách toàn bộ danh mục thuộc sở hữu của mình |
| **UC-08** | Get Category Detail | User xem thông tin chi tiết của một danh mục cụ thể theo ID |
| **UC-09** | Update Category | User cập nhật tên, `icon`, `color` hoặc loại danh mục (nếu chưa phát sinh dữ liệu liên quan) |
| **UC-10** | Delete Category | User xóa một danh mục (chỉ thành công khi chưa có giao dịch, ngân sách hoặc mẫu định kỳ tham chiếu) |

---

### Nhóm 4 – Transaction Management (`UC-11` → `UC-16`, `UC-37`)

Nhóm chức năng cốt lõi phục vụ ghi chép, tìm kiếm, lọc và xuất lịch sử thu chi hằng ngày.

| Mã UC | Tên Use Case | Mô tả ngắn gọn |
| :--- | :--- | :--- |
| **UC-11** | Create Transaction | User ghi nhận giao dịch thu/chi mới (số tiền, ngày, mô tả, `category_id`, và tùy chọn `wallet_id`) |
| **UC-12** | Get Transactions | User xem danh sách giao dịch của mình (hỗ trợ phân trang và sắp xếp theo ngày) |
| **UC-13** | Get Transaction Detail | User xem thông tin chi tiết của một giao dịch cụ thể theo ID |
| **UC-14** | Update Transaction | User chỉnh sửa thông tin giao dịch đã ghi nhận (số tiền, danh mục, ví, ngày, mô tả) |
| **UC-15** | Delete Transaction | User xóa vĩnh viễn một giao dịch bị nhập nhầm hoặc không còn cần thiết |
| **UC-16** | Filter & Search Transactions | User lọc và tìm kiếm giao dịch theo khoảng ngày, loại, danh mục, ví (`wallet_id`), khoảng tiền (`min_amount`, `max_amount`) và từ khóa mô tả (`keyword`) |
| **UC-37** | Export Transactions CSV | *(Mới v1)* User xuất danh sách giao dịch theo bộ lọc hiện tại ra file `.csv` (UTF-8 BOM) phục vụ lưu trữ hoặc đối soát trên Excel |

---

### Nhóm 5 – Financial Statistics (`UC-17` → `UC-21`, `UC-38`)

Nhóm chức năng tổng hợp, phân tích tỷ trọng và xu hướng biến động tài chính cá nhân.

| Mã UC | Tên Use Case | Mô tả ngắn gọn |
| :--- | :--- | :--- |
| **UC-17** | Get Total Income | Tính tổng số tiền thu nhập của User (toàn thời gian hoặc theo khoảng ngày) |
| **UC-18** | Get Total Expense | Tính tổng số tiền chi tiêu của User (toàn thời gian hoặc theo khoảng ngày) |
| **UC-19** | Get Balance | Tính số dư thu – chi dựa trên chênh lệch giữa tổng thu và tổng chi |
| **UC-20** | Get Monthly Statistics | Thống kê tổng thu, tổng chi và số dư chênh lệch theo từng tháng/năm cụ thể |
| **UC-21** | Get Category Statistics | Tổng hợp số tiền và tỷ trọng `%` thu/chi theo từng danh mục |
| **UC-38** | Get Cashflow Trend & Comparison | *(Mới v1)* Thống kê chuỗi thời gian thu – chi (theo từng ngày trong tháng hoặc 12 tháng trong năm) kèm tỷ lệ `%` tăng/giảm so với kỳ liền trước |

---

### Nhóm 6 – Wallet Management (`UC-24` → `UC-28`) *(Mới v1)*

Nhóm chức năng quản lý đa nguồn tiền (Tiền mặt, Ngân hàng, Ví điện tử...) và điều chuyển tiền nội bộ giữa các ví.

| Mã UC | Tên Use Case | Mô tả ngắn gọn |
| :--- | :--- | :--- |
| **UC-24** | Create Wallet | User tạo ví/nguồn tiền mới (`name`, `type`, `initial_balance >= 0`, tùy chọn `icon`, `color`) |
| **UC-25** | Get Wallets | User lấy danh sách ví kèm **số dư thực tế hiện tại** của từng ví và tổng tài sản ròng trên các ví đang hoạt động |
| **UC-26** | Update Wallet | User chỉnh sửa tên ví, loại ví, số dư đầu kỳ, `icon`/`color` hoặc trạng thái lưu trữ (`is_archived`) |
| **UC-27** | Delete Wallet | User xóa một ví (chỉ thành công khi chưa có giao dịch, chuyển khoản, lịch định kỳ hoặc sổ nợ nào gắn với ví đó) |
| **UC-28** | Transfer Between Wallets | User chuyển tiền nội bộ từ ví nguồn (`from_wallet_id`) sang ví đích (`to_wallet_id`) một cách nguyên tử (ACID), không tính vào thống kê thu/chi |

**Kết quả của nhóm:**
- Phân tách rõ số dư thực tế ở từng nguồn tiền thay vì chỉ có một con số tổng chung.
- Hỗ trợ rút tiền mặt từ ATM hoặc nạp ví điện tử qua thao tác chuyển tiền nội bộ mà không làm sai lệch báo cáo chi tiêu.

---

### Nhóm 7 – Budget Management (`UC-29` → `UC-32`) *(Mới v1)*

Nhóm chức năng lập kế hoạch ngân sách hằng tháng theo danh mục chi tiêu và cảnh báo sớm khi sắp vượt hạn mức.

| Mã UC | Tên Use Case | Mô tả ngắn gọn |
| :--- | :--- | :--- |
| **UC-29** | Create Budget | User thiết lập hạn mức chi tiêu (`limit_amount > 0`) cho một danh mục `expense` trong tháng và năm xác định |
| **UC-30** | Get Monthly Budgets | User xem danh sách ngân sách của tháng kèm số tiền thực chi (`spent_amount`), số dư hạn mức còn lại (`remaining_amount`), `%` đã dùng và mức cảnh báo (`safe` / `warning` / `exceeded`) |
| **UC-31** | Update Budget | User điều chỉnh số tiền hạn mức (`limit_amount`) của một ngân sách đã thiết lập |
| **UC-32** | Delete Budget | User xóa một thiết lập hạn mức ngân sách khỏi tháng |

**Kết quả của nhóm:**
- Tự động đối chiếu chi tiêu thực tế trong bảng `transactions` với hạn mức đã đặt.
- Cảnh báo trực quan 3 cấp độ: An toàn (`< 80%`), Sắp chạm trần (`80% – < 100%`), và Vượt ngân sách (`>= 100%`).

---

### Nhóm 8 – Recurring Transactions (`UC-33` → `UC-36`) *(Mới v1)*

Nhóm chức năng tự động hóa việc ghi nhận các khoản thu nhập và chi tiêu lặp lại theo chu kỳ cố định.

| Mã UC | Tên Use Case | Mô tả ngắn gọn |
| :--- | :--- | :--- |
| **UC-33** | Create Recurring Rule | User tạo mẫu giao dịch định kỳ (`frequency`: daily/weekly/monthly/yearly, `start_date`, `end_date`, `amount`, `type`, `category_id`, tùy chọn `wallet_id`) |
| **UC-34** | Get Recurring Rules | User xem danh sách các mẫu giao dịch định kỳ cùng ngày thực thi kế tiếp (`next_run_date`) và trạng thái `is_active` |
| **UC-35** | Update / Toggle Recurring | User chỉnh sửa thông tin mẫu định kỳ hoặc tạm dừng / kích hoạt lại (`is_active`) lịch lặp lại (hoặc xóa mẫu định kỳ mà vẫn giữ lịch sử giao dịch đã sinh) |
| **UC-36** | Process Due Recurring | Hệ thống quét các mẫu định kỳ đang hoạt động có `next_run_date <= CURRENT_DATE`, tự động sinh giao dịch vào bảng `transactions` (đảm bảo idempotent, không sinh trùng) và tính `next_run_date` kế tiếp |

**Kết quả của nhóm:**
- Giảm thao tác nhập tay lặp đi lặp lại cho tiền thuê nhà, hóa đơn Internet, gói dịch vụ tháng hoặc lương cố định.

---

### Nhóm 9 – Debt Management / Quản lý Sổ nợ (`UC-39` → `UC-44`) *(Mới v1)*

Nhóm chức năng theo dõi các khoản **Cho vay (`lend` – Phải thu)** và **Đi vay (`borrow` – Phải trả)** cùng lịch sử thanh toán nợ nhiều đợt.

| Mã UC | Tên Use Case | Mô tả ngắn gọn |
| :--- | :--- | :--- |
| **UC-39** | Create Debt | User ghi nhận khoản Cho vay (`lend`) hoặc Đi vay (`borrow`) mới: `person_name`, `principal_amount > 0`, `start_date`, `due_date`, mô tả và tùy chọn `wallet_id` |
| **UC-40** | Get Debts & Summary | User lấy danh sách sổ nợ (lọc theo loại `lend`/`borrow`, trạng thái `ongoing`/`settled`, cờ quá hạn `is_overdue`, tìm theo `person_name`) kèm tổng hợp: Tổng phải thu, Tổng phải trả, Dư nợ ròng |
| **UC-41** | Get Debt Detail | User xem chi tiết một khoản nợ, số tiền đã trả (`paid_amount`), dư nợ còn lại (`remaining_amount`) và lịch sử các đợt thanh toán (`debt_payments`) |
| **UC-42** | Update Debt | User cập nhật thông tin khoản nợ (`person_name`, `due_date`, mô tả, hoặc điều chỉnh `principal_amount` không thấp hơn tổng số tiền đã thanh toán) |
| **UC-43** | Record Debt Payment | User ghi nhận một đợt trả nợ / thu nợ (`amount > 0`, `payment_date`, tùy chọn `wallet_id`). Kiểm tra `amount <= remaining_amount` và tự động chuyển trạng thái khoản nợ sang `settled` khi trả đủ 100% |
| **UC-44** | Delete Debt | User xóa khoản nợ bị nhập nhầm (xóa kèm lịch sử các đợt thanh toán con của khoản nợ đó) |

**Kết quả của nhóm:**
- Kiểm soát chặt chẽ công nợ hai chiều, hỗ trợ trả góp nhiều lần và tự động đánh dấu khoản nợ quá hạn trả (`due_date < CURRENT_DATE`).
- Liên kết tùy chọn với Ví tiền để phản ánh đúng lượng tiền mặt ra/vào ví mà không làm nhiễu biểu đồ thu/chi tiêu dùng.

---

## 3. Bảng tổng hợp Actor – Nhóm chức năng – Phạm vi Use Case

| Actor | Nhóm chức năng | Phạm vi Use Case | Phiên bản | Kết quả chính |
| :--- | :--- | :--- | :---: | :--- |
| **Guest** | 1. Authentication | `UC-01`, `UC-02` | v0 | Đăng ký tài khoản (tự tạo danh mục mẫu) & đăng nhập nhận JWT |
| **User** | 1. Authentication | `UC-03` → `UC-05` | v0 | Xác thực phiên, đổi mật khẩu và đăng xuất an toàn |
| **User** | 2. User Profile | `UC-22`, `UC-23` | v0 | Xem và cập nhật hồ sơ cá nhân |
| **User** | 3. Category Management | `UC-06` → `UC-10` | v0 + v1 | Quản lý danh mục thu/chi kèm biểu tượng và màu sắc |
| **User** | 4. Transaction Management | `UC-11` → `UC-16`, `UC-37` | v0 + v1 | Ghi chép, tìm kiếm từ khóa, lọc nâng cao và xuất file CSV |
| **User** | 5. Financial Statistics | `UC-17` → `UC-21`, `UC-38` | v0 + v1 | Tổng hợp thu/chi/số dư, tỷ trọng danh mục & xu hướng dòng tiền |
| **User** | 6. Wallet Management | `UC-24` → `UC-28` | **Mới v1** | Quản lý đa ví, theo dõi số dư từng ví & chuyển tiền nội bộ |
| **User** | 7. Budget Management | `UC-29` → `UC-32` | **Mới v1** | Thiết lập hạn mức ngân sách tháng & cảnh báo vượt chi |
| **User** | 8. Recurring Transactions | `UC-33` → `UC-36` | **Mới v1** | Thiết lập và tự động sinh giao dịch thu/chi định kỳ |
| **User** | 9. Debt Management | `UC-39` → `UC-44` | **Mới v1** | Quản lý sổ nợ đi vay/cho vay, trả nợ từng phần & nhắc quá hạn |

---

## 4. Sơ đồ Use Case & Luồng hoạt động (Diagrams)

### 4.1. Sơ đồ phân rã 44 Use Case theo Actor và 9 Nhóm chức năng

```mermaid
flowchart LR
    Guest(["Guest (Khách)"])
    User(["User (Đã đăng nhập)"])

    subgraph Auth["Nhóm 1: Authentication"]
        UC01["UC-01: Register"]
        UC02["UC-02: Login"]
        UC03["UC-03: Logout"]
        UC04["UC-04: Get Current User"]
        UC05["UC-05: Change Password"]
    end

    subgraph Profile["Nhóm 2: User Profile"]
        UC22["UC-22: View Profile"]
        UC23["UC-23: Update Profile"]
    end

    subgraph Category["Nhóm 3: Category Management"]
        UC06["UC-06..10: CRUD Categories (Icon & Color)"]
    end

    subgraph Transaction["Nhóm 4: Transaction Management"]
        UC11["UC-11..15: CRUD Transactions"]
        UC16["UC-16: Filter & Keyword Search"]
        UC37["UC-37: Export Transactions CSV"]
    end

    subgraph Statistics["Nhóm 5: Financial Statistics"]
        UC17["UC-17..21: Balance, Monthly & Category Stats"]
        UC38["UC-38: Cashflow Trend & Period Comparison"]
    end

    subgraph Wallet["Nhóm 6: Wallet Management (v1)"]
        UC24["UC-24..27: CRUD Wallets & Balances"]
        UC28["UC-28: Transfer Between Wallets"]
    end

    subgraph Budget["Nhóm 7: Budget Management (v1)"]
        UC29["UC-29..32: Monthly Budgets & Alert Status"]
    end

    subgraph Recurring["Nhóm 8: Recurring Transactions (v1)"]
        UC33["UC-33..35: Manage Recurring Rules"]
        UC36["UC-36: Process Due Recurring"]
    end

    subgraph Debt["Nhóm 9: Debt Management (v1)"]
        UC39["UC-39..42, 44: CRUD Debts & Summary"]
        UC43["UC-43: Record Debt Payment"]
    end

    Guest --> UC01
    Guest --> UC02

    User --> UC03
    User --> UC04
    User --> UC05
    User --> Profile
    User --> Category
    User --> Transaction
    User --> Statistics
    User --> Wallet
    User --> Budget
    User --> Recurring
    User --> Debt
```

### 4.2. Sơ đồ luồng nghiệp vụ đa module trên Backend v1

```mermaid
sequenceDiagram
    actor User as User (JWT Authenticated)
    participant API as FastAPI Backend
    participant DB as PostgreSQL

    User->>API: POST /api/v1/wallets (UC-24: Tạo Ví Ngân hàng & Tiền mặt)
    API->>DB: Lưu bảng wallets (initial_balance)
    DB-->>API: 201 Created

    User->>API: POST /api/v1/budgets (UC-29: Đặt hạn mức Ăn uống tháng này)
    API->>DB: Kiểm tra category (expense) thuộc User & lưu bảng budgets
    DB-->>API: 201 Created

    User->>API: POST /api/v1/transactions (UC-11: Chi ăn trưa từ Ví Tiền mặt)
    API->>DB: Kiểm tra Composite FK (category, wallet) & lưu giao dịch
    DB-->>API: 201 Created

    User->>API: GET /api/v1/budgets?year=2026&month=12 (UC-30)
    API->>DB: Tổng hợp chi tiêu thực tế đối chiếu limit_amount
    DB-->>API: Trả về spent, remaining, percentage & alert_status
    API-->>User: 200 OK

    User->>API: POST /api/v1/debts/{id}/payments (UC-43: Thu nợ về Ví Ngân hàng)
    API->>DB: Kiểm tra amount <= remaining_amount, lưu debt_payments & cập nhật status
    DB-->>API: Trả về khoản nợ cập nhật (settled nếu remaining = 0)
    API-->>User: 200 OK
```

---

## 5. Business Rules – Quy tắc nghiệp vụ (v0 + v1)

### 5.1. Authentication & Account Rules

| ID | Rule | Description |
| :--- | :--- | :--- |
| **BR-01** | User Ownership | Người dùng chỉ được xem và quản lý dữ liệu thuộc về tài khoản của chính mình (`user_id`). |
| **BR-02** | Authentication | Người dùng phải đăng nhập hợp lệ trước khi sử dụng các API nghiệp vụ từ `UC-03` đến `UC-44`. |
| **BR-03** | Unique Account | Mỗi người (1 `email` chuẩn hóa chữ thường) chỉ được đăng ký tối đa 1 tài khoản duy nhất; `username` và `email` là duy nhất không phân biệt hoa/thường trên toàn hệ thống. |
| **BR-04** | Password Security | Mật khẩu phải được băm an toàn bằng Argon2; khi đổi mật khẩu (`UC-05`), các Refresh Token cũ phải bị thu hồi. |
| **BR-23** | Default Onboarding Data | *(Mới v1)* Khi đăng ký tài khoản mới (`UC-01`), hệ thống tự động khởi tạo bộ 15 danh mục cơ bản (10 Chi tiêu + 5 Thu nhập phổ biến) để người dùng ghi nhận giao dịch ngay; người dùng cũng có thể gọi khôi phục (`POST /categories/seed-defaults`) để bổ sung lại các mục mặc định đã xóa mà không ghi đè danh mục hiện có. |

### 5.2. Category Management Rules

| ID | Rule | Description |
| :--- | :--- | :--- |
| **BR-05** | Category Ownership | Người dùng chỉ được thao tác trên danh mục thuộc tài khoản của mình. |
| **BR-06** | Category Type | Danh mục chỉ nhận một trong hai loại: `income` hoặc `expense`. |
| **BR-07** | Category Uniqueness | Trong cùng một tài khoản, không cho phép hai danh mục trùng `(name, type)`. |
| **BR-08** | Category Deletion | Không cho phép xóa danh mục nếu đang được tham chiếu bởi bất kỳ giao dịch, ngân sách hoặc mẫu định kỳ nào (`ON DELETE RESTRICT`). |
| **BR-22** | Category Type Update | Không cho phép đổi `type` của danh mục nếu danh mục đã được tham chiếu bởi giao dịch, ngân sách hoặc mẫu định kỳ. |

### 5.3. Transaction Management Rules

| ID | Rule | Description |
| :--- | :--- | :--- |
| **BR-09** | Positive Amount | Số tiền giao dịch phải lớn hơn `0`. |
| **BR-10** | Transaction Type | Giao dịch chỉ nhận loại `income` hoặc `expense`. |
| **BR-11** | Category & Wallet Validation | Danh mục phải thuộc User hiện tại và khớp `type`. Nếu giao dịch có chỉ định `wallet_id`, ví đó phải thuộc về chính User hiện tại. |
| **BR-12** | Transaction Date | Ngày giao dịch là bắt buộc; cho phép ngày quá khứ, hiện tại hoặc tương lai. |
| **BR-13** | Transaction Deletion | Xóa giao dịch là xóa vĩnh viễn khỏi Database (`Hard Delete`). |
| **BR-14** | Transaction Ownership | Người dùng chỉ được xem, sửa, xóa và xuất CSV các giao dịch của chính mình. |

### 5.4. Financial Statistics Rules

| ID | Rule | Description |
| :--- | :--- | :--- |
| **BR-15** | Statistics Ownership | Thống kê chỉ tính trên giao dịch thuộc `user_id` hiện tại. |
| **BR-16** | Balance Calculation | Chênh lệch thu – chi kỳ báo cáo được tính bằng `total_income - total_expense` từ bảng `transactions` (không bao gồm chuyển ví nội bộ hay gốc vay/trả nợ). |
| **BR-17** | Empty Statistics | Khi không có giao dịch thỏa điều kiện, các chỉ số tổng trả về `0.00` và tỷ lệ biến động được xử lý an toàn không chia cho `0`. |
| **BR-18** | Statistics Period | Nếu không truyền khoảng thời gian ở thống kê tổng, hệ thống tính trên toàn bộ lịch sử giao dịch. |

### 5.5. User Profile & General Data Rules

| ID | Rule | Description |
| :--- | :--- | :--- |
| **BR-19** | Profile Update | `username` và `email` là định danh cố định không thể thay đổi sau khi tạo tài khoản; người dùng chỉ được phép cập nhật tên hiển thị (`full_name`) và đổi mật khẩu (`UC-05`). |
| **BR-20** | Data Integrity | Mối quan hệ giữa `User` với mọi bảng nghiệp vụ phải được bảo vệ bằng khóa ngoại và **Composite Foreign Key** trong PostgreSQL. |
| **BR-21** | Financial Precision | Toàn bộ trường tiền tệ bắt buộc dùng `NUMERIC(15,2)` / `Decimal`, tuyệt đối không dùng `FLOAT`. |

### 5.6. Wallet & Internal Transfer Rules *(Mới v1)*

| ID | Rule | Description |
| :--- | :--- | :--- |
| **BR-24** | Wallet Uniqueness | Trong cùng một tài khoản, tên ví (`name`) là duy nhất và `initial_balance >= 0`. |
| **BR-25** | Wallet Balance & Non-Negative Guard | Số dư hiện tại của ví được tính động chính xác từ `initial_balance` cộng các dòng tiền vào ví (giao dịch `income`, nhận chuyển khoản, đi vay nhận về ví, thu hồi nợ về ví) trừ các dòng tiền ra khỏi ví (giao dịch `expense`, chuyển khoản đi, cho vay xuất từ ví, trả nợ từ ví). Số dư thực tế của mọi ví luôn được bảo vệ **không bao giờ âm (`current_balance >= 0`)** — mọi thao tác chi tiêu, chuyển tiền, cho vay, trả nợ hoặc chỉnh sửa làm số dư ví xuống dưới `0` đều bị từ chối (`400 Bad Request`). |
| **BR-26** | Wallet Deletion | Không cho phép xóa ví đã phát sinh giao dịch, chuyển khoản, lịch định kỳ hoặc khoản nợ/thanh toán nợ (`ON DELETE RESTRICT`); người dùng có thể dùng cờ `is_archived` để ẩn ví cũ. |
| **BR-27** | Atomic Internal Transfer | Chuyển tiền giữa hai ví (`UC-28`) yêu cầu `from_wallet_id != to_wallet_id`, `amount > 0`, cả hai ví cùng thuộc User và được ghi nhận nguyên tử, không tính vào thu nhập hay chi tiêu. |

### 5.7. Budget Management Rules *(Mới v1)*

| ID | Rule | Description |
| :--- | :--- | :--- |
| **BR-28** | Expense-Only Budget | Ngân sách chi tiêu chỉ được phép gắn với danh mục thuộc loại `expense` của chính User đó và `limit_amount > 0`. |
| **BR-29** | Unique Monthly Budget | Mỗi danh mục chi tiêu chỉ có tối đa một bản ghi ngân sách trong cùng một `(year, month)`. |
| **BR-30** | Budget Alert Thresholds | Tiến độ ngân sách phân thành 3 mức dựa trên `percentage = (spent_amount / limit_amount) * 100`: `safe` (`< 80%`), `warning` (`80%` đến `< 100%`), và `exceeded` (`>= 100%`). |

### 5.8. Recurring Transaction Rules *(Mới v1)*

| ID | Rule | Description |
| :--- | :--- | :--- |
| **BR-31** | Valid Recurring Schedule | Lịch định kỳ phải có `frequency` thuộc `('daily', 'weekly', 'monthly', 'yearly')` và nếu có `end_date` thì `end_date >= start_date`. |
| **BR-32** | Idempotent Execution & Lifecycle | Tiến trình sinh giao dịch định kỳ (`UC-36`) tự động xử lý các mẫu có `is_active = true` và `next_run_date <= CURRENT_DATE`, tịnh tiến `next_run_date` và đảm bảo gọi nhiều lần trong ngày không bao giờ sinh trùng giao dịch. Khi mẫu có đặt trước hạn cuối (`end_date`) chạy hết kỳ cuối (`next_run_date > end_date`), hệ thống tự động ngắt kích hoạt và phân loại sang trạng thái **Đến hạn (`expired`)** — tách biệt hoàn toàn với trạng thái **Tạm dừng (`paused`)** do người dùng chủ động dừng tạm để tái sử dụng lại sau. |
| **BR-33** | Historical Preservation | Khi tạm dừng hoặc xóa mẫu giao dịch định kỳ, các giao dịch thực tế đã từng được sinh ra trong bảng `transactions` vẫn được giữ nguyên (`ON DELETE SET NULL`). |

### 5.9. Debt Management Rules *(Mới v1)*

| ID | Rule | Description |
| :--- | :--- | :--- |
| **BR-34** | Debt Classification | Khoản nợ chỉ nhận một trong hai loại: `lend` (Cho vay – Phải thu) hoặc `borrow` (Đi vay – Phải trả), với `principal_amount > 0` và `due_date >= start_date` (nếu có). |
| **BR-35** | Repayment Cap | Tổng số tiền các đợt thanh toán (`debt_payments`) của một khoản nợ không bao giờ được vượt quá `principal_amount` (`payment_amount <= remaining_amount`). |
| **BR-36** | Auto Settlement | Khi tổng tiền đã thanh toán bằng `principal_amount` (`remaining_amount == 0`), trạng thái khoản nợ tự động chuyển thành `settled`; nếu chỉnh sửa tăng `principal_amount` lớn hơn số đã trả, trạng thái trở lại `ongoing`. |
| **BR-37** | Principal Reduction Guard | Không cho phép cập nhật giảm `principal_amount` của khoản nợ xuống thấp hơn tổng số tiền đã thanh toán (`paid_amount`). |
| **BR-38** | Overdue Detection | Khoản nợ có trạng thái `ongoing` và `due_date < CURRENT_DATE` được hệ thống tự động đánh dấu `is_overdue = true` khi truy vấn. |
