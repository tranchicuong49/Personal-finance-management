# Personal Finance Management System (PFMS)

**Hệ thống quản lý thu chi cá nhân**

---

## 1. Giới thiệu & Ý tưởng chính

**Personal Finance Management System (PFMS)** là hệ thống Backend cho phép người dùng quản lý tình hình tài chính cá nhân thông qua việc ghi nhận các khoản thu nhập và chi tiêu hằng ngày.

Thay vì ghi chép thủ công rời rạc, người dùng có thể lưu trữ, phân loại, tra cứu và thống kê các giao dịch tài chính của mình một cách tập trung, minh bạch và chính xác trên hệ thống.

---

## 2. Mục tiêu của dự án

- Xây dựng **RESTful API** phục vụ bài toán quản lý tài chính cá nhân.
- Quản lý thông tin người dùng và xác thực tài khoản an toàn bằng **JWT Access Token** kết hợp **Refresh Token (HttpOnly Cookie)**.
- Lưu trữ dữ liệu tài chính bền vững bằng hệ quản trị cơ sở dữ liệu **PostgreSQL**.
- Hỗ trợ quản lý đầy đủ các khoản thu nhập, chi tiêu và danh mục giao dịch.
- Cung cấp các API thống kê giúp người dùng theo dõi tình hình tài chính theo thời gian và danh mục.

---

## 3. Đối tượng sử dụng

- Cá nhân muốn theo dõi thu nhập và chi tiêu hằng ngày.
- Người dùng muốn phân loại các khoản thu/chi theo từng danh mục cụ thể (ăn uống, đi lại, lương, thưởng,...).
- Người dùng muốn xem tổng quan tình hình tài chính theo ngày, tháng hoặc khoảng thời gian tùy chọn.

---

## 4. Các chức năng chính

Hệ thống được thiết kế theo 5 nhóm chức năng cốt lõi (23 Use Cases):

| STT | Nhóm chức năng | Mô tả chi tiết |
| :-: | :--- | :--- |
| 1 | **Authentication** | Đăng ký, đăng nhập, xác thực JWT, làm mới phiên qua HttpOnly cookie, đăng xuất và đổi mật khẩu |
| 2 | **User Management** | Xem và cập nhật thông tin hồ sơ tài khoản cá nhân |
| 3 | **Category Management** | Tạo, xem danh sách, xem chi tiết, sửa, xóa danh mục thu nhập và chi tiêu |
| 4 | **Transaction Management** | Ghi nhận, xem chi tiết, chỉnh sửa, xóa, phân trang và lọc giao dịch |
| 5 | **Statistics** | Thống kê tổng thu, tổng chi, số dư, báo cáo theo tháng và tỷ trọng theo danh mục |

---

## 5. Công nghệ sử dụng

- **Ngôn ngữ & Framework:** Python, FastAPI, Uvicorn
- **Cơ sở dữ liệu:** PostgreSQL (`psycopg`)
- **ORM & Migration:** SQLAlchemy, Alembic
- **Bảo mật & Xác thực:** `pwdlib` (Argon2), PyJWT (JWT Access Token + Refresh Token)
- **Kiểm tra dữ liệu & Cấu hình:** Pydantic, Pydantic Settings
- **Kiểm thử (Testing):** Pytest, HTTPX
- **Công cụ phát triển:** PyCharm, uv, Git, GitHub

---

## 6. Cấu trúc thư mục dự án

```text
personal-finance-management/
│
├── app/                         # Mã nguồn chính của ứng dụng
│   ├── __init__.py
│   ├── main.py                  # Điểm khởi chạy FastAPI, cấu hình CORS và đăng ký routers
│   │
│   ├── core/                    # Cấu hình và thành phần bảo mật dùng chung
│   │   ├── __init__.py
│   │   ├── config.py            # Đọc cấu hình ứng dụng từ biến môi trường (.env)
│   │   └── security.py          # Hash mật khẩu (Argon2), xử lý JWT và Refresh Token
│   │
│   ├── db/                      # Kết nối và làm việc với database
│   │   ├── __init__.py
│   │   ├── base.py              # Lớp Base dùng chung cho SQLAlchemy models & Alembic
│   │   └── session.py           # Tạo engine, SessionLocal và dependency get_db
│   │
│   ├── models/                  # SQLAlchemy models – ánh xạ các bảng DB
│   │   ├── __init__.py
│   │   ├── user.py              # Bảng users
│   │   ├── refresh_token.py     # Bảng refresh_tokens
│   │   ├── category.py          # Bảng categories
│   │   └── transaction.py       # Bảng transactions
│   │
│   ├── schemas/                 # Pydantic schemas – định dạng & kiểm tra request/response
│   │   ├── __init__.py
│   │   ├── user.py              # Dữ liệu đăng ký, đăng nhập, hồ sơ và đổi mật khẩu
│   │   ├── category.py          # Dữ liệu tạo, cập nhật, trả về category
│   │   ├── transaction.py       # Dữ liệu tạo, cập nhật, phân trang transaction
│   │   └── statistics.py        # Dữ liệu phản hồi thống kê thu chi
│   │
│   ├── routers/                 # Các nhóm API endpoint
│   │   ├── __init__.py
│   │   ├── auth.py              # Đăng ký, đăng nhập, refresh, đăng xuất, đổi mật khẩu
│   │   ├── users.py             # Xem và cập nhật hồ sơ cá nhân (/users/me)
│   │   ├── categories.py        # CRUD danh mục (/categories)
│   │   ├── transactions.py      # CRUD, phân trang và lọc giao dịch (/transactions)
│   │   └── statistics.py        # API thống kê tài chính (/statistics)
│   │
│   ├── services/                # Xử lý nghiệp vụ, tách biệt khỏi router
│   │   ├── __init__.py
│   │   ├── auth_service.py        # Logic nghiệp vụ xác thực & phiên đăng nhập
│   │   ├── user_service.py        # Logic cập nhật hồ sơ người dùng
│   │   ├── category_service.py    # Logic nghiệp vụ danh mục
│   │   ├── transaction_service.py # Logic nghiệp vụ giao dịch
│   │   └── statistics_service.py  # Logic tính toán thống kê tài chính
│   │
│   └── dependencies/            # Dependencies dùng chung cho API
│       ├── __init__.py
│       └── auth.py              # Giải mã JWT và lấy user hiện tại (get_current_user)
│
├── docs/                        # Tài liệu phân tích & thiết kế hệ thống
│   ├── usecase-final.md         # Đặc tả 23 Use Case, sơ đồ và 22 Business Rules
│   └── database-design.md       # Thiết kế chi tiết CSDL, ràng buộc và ERD
│
├── migrations/                  # Quản lý phiên bản cơ sở dữ liệu với Alembic
│   ├── versions/                # Các file migration tạo bảng
│   ├── env.py                   # Kết nối Alembic với config và Base.metadata
│   └── script.py.mako
│
├── tests/                       # Bộ kiểm thử tự động (Pytest + HTTPX)
│   ├── __init__.py
│   ├── conftest.py              # Fixture DB in-memory và HTTPX ASGI client dùng chung
│   ├── test_auth.py             # Kiểm thử xác thực, phiên cookie & hồ sơ cá nhân
│   ├── test_categories.py       # Kiểm thử API danh mục & ràng buộc BR-05..BR-08, BR-22
│   ├── test_transactions.py     # Kiểm thử API giao dịch, phân trang & bộ lọc
│   └── test_statistics.py       # Kiểm thử các API thống kê tài chính
│
├── .env                         # Biến môi trường riêng (không đưa lên Git)
├── .env.example                 # Mẫu các biến môi trường cần thiết
├── .gitignore                   # Những file/thư mục Git không theo dõi
├── alembic.ini                  # Cấu hình đường dẫn Alembic
├── pyproject.toml               # Khai báo project, cấu hình pytest và dependencies cho uv
├── uv.lock                      # Khóa phiên bản dependencies do uv quản lý
└── README.md                    # Giới thiệu, cấu trúc, cách cài đặt và chạy dự án
```

---

## 7. Hướng dẫn cài đặt và chạy dự án

### Yêu cầu môi trường
- Python >= 3.11
- PostgreSQL
- `uv` (trình quản lý gói và môi trường ảo Python)

### Các bước thực hiện

1. **Cài đặt thư viện phụ thuộc (làm 1 lần):**
   ```bash
   uv sync
   ```

2. **Cấu hình biến môi trường (làm 1 lần):**
   Tạo file `.env` từ file mẫu `.env.example` và điền thông tin kết nối PostgreSQL cũng như khóa bí mật JWT:
   ```bash
   cp .env.example .env
   ```

3. **Khởi tạo và cập nhật bảng dữ liệu với Alembic (làm 1 lần):**
   ```bash
   uv run alembic upgrade head
   ```

4. **Chạy server phát triển:**
   ```bash
   uv run fastapi dev app/main.py
   ```
   *(Hoặc chạy qua Uvicorn: `uv run uvicorn app.main:app --reload`)*

5. **Kiểm thử API:**
   - Truy cập Swagger UI tại: `http://127.0.0.1:8000/docs`
   - Chạy bộ kiểm thử tự động:
     ```bash
     uv run pytest -v
     ```
