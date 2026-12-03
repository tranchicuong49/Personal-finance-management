# Đặc tả Use Case – Hệ thống Quản lý Thu Chi Cá nhân (PFMS)

**Phiên bản:** 1.0  
**Phạm vi:** Backend RESTful API (FastAPI + PostgreSQL)

Tài liệu này tổng hợp và mô tả chi tiết các tác nhân (Actor), quyền hạn, giới hạn cũng như danh sách 23 Use Case cốt lõi của hệ thống **Personal Finance Management System (PFMS)** trong phiên bản 1.0.

---

## 1. Actor và Quyền hạn

Trong phiên bản 1.0, hệ thống chỉ phục vụ một vai trò người dùng chính (người dùng cá nhân), được phân tách thành 2 trạng thái tương tác là **Guest** và **User**:

| Actor | Mô tả |
| :--- | :--- |
| **Guest** | Người dùng chưa đăng nhập hoặc chưa có tài khoản trên hệ thống |
| **User** | Người dùng đã đăng ký tài khoản và xác thực thành công bằng JWT |

> **Lưu ý:** `Guest` và `User` là hai trạng thái tương tác khác nhau trong vòng đời sử dụng hệ thống, không phải hai loại tài khoản phân quyền khác nhau.

---

### 1.1. Guest – Khách

**Mô tả:** Người dùng truy cập hệ thống ở trạng thái chưa xác thực (chưa gửi kèm hoặc chưa có Access Token hợp lệ).

**Quyền hạn:**
- Đăng ký tài khoản mới trên hệ thống.
- Đăng nhập bằng thông tin tài khoản đã tạo để nhận JWT.
- Truy cập các endpoint công khai (ví dụ: kiểm tra trạng thái hoạt động của hệ thống `/`, `/health`, xem tài liệu Swagger UI).

**Giới hạn:**
- Không được phép xem hoặc chỉnh sửa thông tin tài khoản cá nhân.
- Không được phép xem hoặc thao tác với danh mục thu/chi.
- Không được phép xem, tạo hay quản lý các giao dịch tài chính.
- Không được phép truy cập các API thống kê tài chính.

**Danh sách Use Case áp dụng:**
- `UC-01`: Register (Đăng ký tài khoản)
- `UC-02`: Login (Đăng nhập)

**Kết quả mong đợi:**  
Guest có thể khởi tạo tài khoản mới hoặc đăng nhập thành công để chuyển sang trạng thái **User** đã xác thực.

---

### 1.2. User – Người dùng đã đăng nhập

**Mô tả:** Người dùng đã đăng nhập thành công và sở hữu JWT hợp lệ để gửi kèm trong mỗi yêu cầu tới API.

**Quyền hạn:**
- Xem và cập nhật thông tin tài khoản cá nhân.
- Thay đổi mật khẩu đăng nhập.
- Quản lý danh mục thu nhập và chi tiêu của riêng mình (tạo, xem, sửa, xóa).
- Quản lý giao dịch tài chính cá nhân (ghi nhận, xem, sửa, xóa).
- Tìm kiếm và lọc danh sách giao dịch theo nhiều tiêu chí.
- Xem các báo cáo, số liệu thống kê tài chính cá nhân.
- Đăng xuất khỏi phiên làm việc hiện tại.

**Giới hạn & Ràng buộc nghiệp vụ:**
- **Cô lập dữ liệu:** Chỉ được phép xem và thao tác trên dữ liệu thuộc quyền sở hữu của chính tài khoản mình; nghiêm cấm truy cập hay chỉnh sửa dữ liệu của User khác.
- **Ràng buộc danh mục khi tạo giao dịch:** Không được tạo giao dịch gắn với danh mục không tồn tại hoặc thuộc về User khác.
- **Ràng buộc toàn vẹn khi xóa danh mục:** Không được xóa danh mục đang có giao dịch tham chiếu đến.
- **Giới hạn phạm vi Version 1.0:** Chưa hỗ trợ các tính năng mở rộng như quản lý ngân sách (Budget) hay quản lý nhiều ví (Multiple Wallets).

**Danh sách Use Case áp dụng:**
- Từ `UC-03` đến `UC-23`.

**Kết quả mong đợi:**  
User quản lý được toàn bộ dữ liệu thu chi cá nhân một cách an toàn, độc lập và theo dõi trực quan tình hình tài chính của bản thân.

---

## 2. Phân nhóm Use Case và Kết quả đạt được

Tổng cộng **23 Use Case** được tổ chức thành **5 nhóm chức năng** tương ứng với các module của hệ thống:

---

### Nhóm 1 – Authentication (`UC-01` → `UC-05`)

Nhóm chức năng chịu trách nhiệm xác thực danh tính, cấp phát token và bảo vệ các tài nguyên riêng tư của người dùng.

| Mã UC | Tên Use Case | Mô tả ngắn gọn |
| :--- | :--- | :--- |
| **UC-01** | Register | Guest cung cấp thông tin hợp lệ (email, username, mật khẩu) để tạo tài khoản mới |
| **UC-02** | Login | Guest xác thực thông tin đăng nhập để hệ thống kiểm tra và cấp JWT Access Token |
| **UC-03** | Logout | User thực hiện đăng xuất, kết thúc phiên sử dụng ở phía Client |
| **UC-04** | Get Current User | Hệ thống giải mã JWT để xác định và trả về thông tin người dùng đang đăng nhập |
| **UC-05** | Change Password | User nhập mật khẩu cũ và mật khẩu mới để cập nhật bảo mật tài khoản |

**Kết quả của nhóm:**
- Hoàn thiện quy trình tạo và xác thực tài khoản người dùng.
- Cấp phát JWT làm cơ chế xác thực chuẩn cho toàn bộ API bảo mật.
- Kiểm soát chặt chẽ quyền truy cập hệ thống giữa Guest và User.
- Cho phép người dùng chủ động đổi mật khẩu và kết thúc phiên làm việc.

---

### Nhóm 2 – User Profile (`UC-22` → `UC-23`)

Nhóm chức năng giúp người dùng quản lý các thông tin hồ sơ cơ bản gắn với tài khoản của mình.

| Mã UC | Tên Use Case | Mô tả ngắn gọn |
| :--- | :--- | :--- |
| **UC-22** | View Profile | User xem thông tin chi tiết hồ sơ cá nhân hiện tại (email, username, ngày tạo,...) |
| **UC-23** | Update Profile | User chỉnh sửa các thông tin cá nhân cơ bản (ví dụ: cập nhật `username`) |

**Kết quả của nhóm:**
- Hỗ trợ người dùng tra cứu thông tin tài khoản bất kỳ lúc nào.
- Cho phép cập nhật tên hiển thị (`username`) linh hoạt.
- Đảm bảo quản lý thông tin cá nhân gọn nhẹ, tách biệt khỏi luồng xác thực.

---

### Nhóm 3 – Category Management (`UC-06` → `UC-10`)

Nhóm chức năng cho phép mỗi người dùng tự định nghĩa hệ thống danh mục thu nhập và chi tiêu phù hợp với thói quen cá nhân.

| Mã UC | Tên Use Case | Mô tả ngắn gọn |
| :--- | :--- | :--- |
| **UC-06** | Create Category | User tạo mới một danh mục thuộc loại thu nhập (`income`) hoặc chi tiêu (`expense`) |
| **UC-07** | Get Categories | User lấy danh sách toàn bộ danh mục thuộc sở hữu của mình |
| **UC-08** | Get Category Detail | User xem thông tin chi tiết của một danh mục cụ thể theo ID |
| **UC-09** | Update Category | User cập nhật tên hoặc thông tin của danh mục đã tạo |
| **UC-10** | Delete Category | User xóa một danh mục (chỉ thành công khi danh mục chưa có giao dịch sử dụng) |

**Kết quả của nhóm:**
- Mỗi User sở hữu bộ danh mục thu và chi độc lập.
- Hỗ trợ đầy đủ thao tác xem danh sách, xem chi tiết, chỉnh sửa và xóa danh mục.
- Xây dựng nền tảng phân loại rõ ràng để phục vụ ghi nhận giao dịch và thống kê.

---

### Nhóm 4 – Transaction Management (`UC-11` → `UC-16`)

Nhóm chức năng cốt lõi phục vụ việc ghi chép, lưu trữ và tra cứu toàn bộ lịch sử thu chi hằng ngày của người dùng.

| Mã UC | Tên Use Case | Mô tả ngắn gọn |
| :--- | :--- | :--- |
| **UC-11** | Create Transaction | User ghi nhận một giao dịch thu/chi mới (số tiền, ngày giao dịch, mô tả, danh mục) |
| **UC-12** | Get Transactions | User xem danh sách các giao dịch của mình (hỗ trợ sắp xếp/phân trang) |
| **UC-13** | Get Transaction Detail | User xem thông tin chi tiết của một giao dịch cụ thể theo ID |
| **UC-14** | Update Transaction | User chỉnh sửa thông tin giao dịch đã ghi nhận (số tiền, danh mục, ngày, ghi chú) |
| **UC-15** | Delete Transaction | User xóa một giao dịch không còn cần thiết hoặc bị nhập nhầm |
| **UC-16** | Filter Transactions | User tìm kiếm và lọc giao dịch theo khoảng thời gian, loại (thu/chi) và danh mục |

**Kết quả của nhóm:**
- Ghi nhận đầy đủ các khoản thu và chi phát sinh trong thực tế.
- Lưu trữ lịch sử giao dịch có cấu trúc, dễ đối chiếu lại khi cần.
- Linh hoạt chỉnh sửa, xóa bỏ các giao dịch sai sót.
- Tra cứu nhanh chóng theo ngày, loại giao dịch hoặc danh mục cụ thể.

---

### Nhóm 5 – Financial Statistics (`UC-17` → `UC-21`)

Nhóm chức năng tổng hợp và phân tích dữ liệu giao dịch để người dùng nắm bắt bức tranh tài chính cá nhân.

| Mã UC | Tên Use Case | Mô tả ngắn gọn |
| :--- | :--- | :--- |
| **UC-17** | Get Total Income | Tính toán tổng số tiền thu nhập của User (toàn bộ hoặc theo khoảng thời gian) |
| **UC-18** | Get Total Expense | Tính toán tổng số tiền chi tiêu của User (toàn bộ hoặc theo khoảng thời gian) |
| **UC-19** | Get Balance | Tính số dư hiện tại dựa trên chênh lệch giữa tổng thu và tổng chi |
| **UC-20** | Get Monthly Statistics | Thống kê tổng thu, tổng chi và số dư theo từng tháng cụ thể |
| **UC-21** | Get Category Statistics | Tổng hợp số tiền và tỷ trọng thu/chi theo từng danh mục |

**Kết quả của nhóm:**
- Tự động hóa việc tính tổng thu và tổng chi, loại bỏ sai sót cộng trừ thủ công.
- Cung cấp ngay số dư chênh lệch thu – chi tại thời điểm tra cứu.
- Giúp người dùng theo dõi biến động tài chính theo từng tháng.
- Phân tích được danh mục nào đang chiếm tỷ trọng chi tiêu hoặc nguồn thu lớn nhất.

---

## 3. Bảng tổng hợp Actor – Use Case – Kết quả

| Actor | Nhóm chức năng | Phạm vi Use Case | Kết quả chính |
| :--- | :--- | :--- | :--- |
| **Guest** | Authentication | `UC-01`, `UC-02` | Đăng ký tài khoản mới và đăng nhập để nhận JWT |
| **User** | Authentication | `UC-03`, `UC-04`, `UC-05` | Xác thực phiên hiện tại, đổi mật khẩu và đăng xuất |
| **User** | User Profile | `UC-22`, `UC-23` | Xem và cập nhật thông tin tài khoản cá nhân |
| **User** | Category Management | `UC-06` → `UC-10` | Quản lý danh mục thu nhập và chi tiêu cá nhân |
| **User** | Transaction Management | `UC-11` → `UC-16` | Ghi nhận, chỉnh sửa, xóa, tìm kiếm và lọc giao dịch |
| **User** | Financial Statistics | `UC-17` → `UC-21` | Theo dõi tổng thu, tổng chi, số dư và phân tích theo tháng/danh mục |

---

## 4. Sơ đồ Use Case & Luồng hoạt động (Diagrams)

### 4.1. Sơ đồ phân rã Use Case theo Actor và Nhóm chức năng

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
        UC06["UC-06: Create Category"]
        UC07["UC-07: Get Categories"]
        UC08["UC-08: Get Category Detail"]
        UC09["UC-09: Update Category"]
        UC10["UC-10: Delete Category"]
    end

    subgraph Transaction["Nhóm 4: Transaction Management"]
        UC11["UC-11: Create Transaction"]
        UC12["UC-12: Get Transactions"]
        UC13["UC-13: Get Transaction Detail"]
        UC14["UC-14: Update Transaction"]
        UC15["UC-15: Delete Transaction"]
        UC16["UC-16: Filter Transactions"]
    end

    subgraph Statistics["Nhóm 5: Financial Statistics"]
        UC17["UC-17: Get Total Income"]
        UC18["UC-18: Get Total Expense"]
        UC19["UC-19: Get Balance"]
        UC20["UC-20: Get Monthly Statistics"]
        UC21["UC-21: Get Category Statistics"]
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
```

### 4.2. Sơ đồ luồng xác thực và gọi API bảo mật

```mermaid
sequenceDiagram
    actor Guest as Guest / User
    participant API as FastAPI Backend
    participant DB as PostgreSQL

    Guest->>API: POST /api/v1/auth/register (UC-01)
    API->>DB: Kiểm tra email & lưu user (mật khẩu đã hash)
    DB-->>API: Trả về thông tin user mới
    API-->>Guest: 201 Created

    Guest->>API: POST /api/v1/auth/login (UC-02)
    API->>DB: Xác thực email & mật khẩu
    DB-->>API: Thông tin hợp lệ
    API-->>Guest: 200 OK + JWT Access Token

    Note over Guest,API: Từ lúc này Guest trở thành User đã xác thực

    Guest->>API: Gọi API Category / Transaction / Statistics (kèm Bearer Token)
    API->>API: Giải mã & xác minh JWT (Dependency)
    API->>DB: Truy vấn / cập nhật dữ liệu theo user_id
    DB-->>API: Kết quả dữ liệu của chính User
    API-->>Guest: 200 OK / 201 Created
```

---

## 5. Business Rules – Quy tắc nghiệp vụ

Các quy tắc nghiệp vụ xác định những điều kiện và nguyên tắc mà hệ thống Personal Finance Management System (PFMS) phải tuân thủ trong quá trình hoạt động.

### 5.1. Authentication & Account Rules

| ID | Rule | Description |
| :--- | :--- | :--- |
| **BR-01** | User Ownership | Người dùng chỉ được xem và quản lý dữ liệu thuộc về tài khoản của chính mình. |
| **BR-02** | Authentication | Người dùng phải đăng nhập trước khi sử dụng các chức năng quản lý hồ sơ, danh mục, giao dịch và thống kê. |
| **BR-03** | Unique Account | Username và email phải là duy nhất trong hệ thống. Không cho phép đăng ký tài khoản có username hoặc email đã tồn tại. |
| **BR-04** | Password Security | Mật khẩu không được lưu dưới dạng văn bản thuần. Hệ thống phải lưu mật khẩu dưới dạng password hash bằng thuật toán an toàn. |

### 5.2. Category Management Rules

| ID | Rule | Description |
| :--- | :--- | :--- |
| **BR-05** | Category Ownership | Người dùng chỉ được tạo, xem, cập nhật và xóa danh mục thuộc về tài khoản của mình. |
| **BR-06** | Category Type | Danh mục chỉ có hai loại: `income` và `expense`. |
| **BR-07** | Category Uniqueness | Trong cùng một tài khoản, không cho phép tạo hai danh mục trùng tên và cùng loại. |
| **BR-08** | Category Deletion | Không cho phép xóa danh mục nếu vẫn còn giao dịch tham chiếu đến danh mục đó. Người dùng phải xử lý các giao dịch liên quan trước khi xóa. |
| **BR-22** | Category Type Update | Không cho phép thay đổi loại danh mục nếu danh mục đã được sử dụng bởi ít nhất một giao dịch. |

### 5.3. Transaction Management Rules

| ID | Rule | Description |
| :--- | :--- | :--- |
| **BR-09** | Positive Amount | Số tiền của mỗi giao dịch phải lớn hơn 0. |
| **BR-10** | Transaction Type | Giao dịch chỉ có hai loại: `income` hoặc `expense`. |
| **BR-11** | Category Validation | Danh mục được chọn phải thuộc về người dùng hiện tại và có loại phù hợp với loại giao dịch. |
| **BR-12** | Transaction Date | Ngày giao dịch là bắt buộc. Hệ thống cho phép nhập ngày trong quá khứ, hiện tại hoặc tương lai. |
| **BR-13** | Transaction Deletion | Khi người dùng xóa giao dịch, dữ liệu giao dịch bị xóa vĩnh viễn khỏi Database (Hard Delete). |
| **BR-14** | Transaction Ownership | Người dùng chỉ được xem, cập nhật và xóa các giao dịch thuộc về tài khoản của mình. |

### 5.4. Financial Statistics Rules

| ID | Rule | Description |
| :--- | :--- | :--- |
| **BR-15** | Statistics Ownership | Các số liệu thống kê chỉ được tính từ những giao dịch thuộc về người dùng hiện tại. |
| **BR-16** | Balance Calculation | Số dư được tính bằng tổng thu trừ tổng chi trong khoảng thời gian được yêu cầu. |
| **BR-17** | Empty Statistics | Nếu không có giao dịch phù hợp với điều kiện thống kê, các giá trị tổng thu, tổng chi và số dư phải trả về 0. |
| **BR-18** | Statistics Period | Nếu người dùng không chỉ định khoảng thời gian, hệ thống mặc định thống kê trên toàn bộ dữ liệu giao dịch hiện có. |

### 5.5. User Profile Rules

| ID | Rule | Description |
| :--- | :--- | :--- |
| **BR-19** | Profile Update | Trong phiên bản 1.0, người dùng chỉ được cập nhật `username` thông qua chức năng cập nhật hồ sơ. Email không được chỉnh sửa. |

### 5.6. General Data Rules

| ID | Rule | Description |
| :--- | :--- | :--- |
| **BR-20** | Data Integrity | Các mối quan hệ giữa User, Category và Transaction phải được đảm bảo bằng các ràng buộc dữ liệu phù hợp trong Database. |
| **BR-21** | Financial Precision | Số tiền phải sử dụng kiểu dữ liệu có độ chính xác thập phân (`NUMERIC`/`DECIMAL`), không sử dụng `FLOAT` để lưu trữ giá trị tiền tệ. |
