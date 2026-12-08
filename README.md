# Personal Finance Management System (PFMS)

**Hệ thống quản lý thu chi cá nhân**

---

## 1. Giới thiệu & Ý tưởng chính

**Personal Finance Management System (PFMS)** là hệ thống Backend cho phép người dùng quản lý tình hình tài chính cá nhân thông qua việc ghi nhận các khoản thu nhập và chi tiêu hằng ngày.

Thay vì ghi chép thủ công rời rạc, người dùng có thể lưu trữ, phân loại, tra cứu và thống kê các giao dịch tài chính của mình một cách tập trung, minh bạch và chính xác trên hệ thống.

---

## 2. Mục tiêu của dự án

- Xây dựng **RESTful API** phục vụ bài toán quản lý tài chính cá nhân.
- Quản lý thông tin người dùng và xác thực tài khoản an toàn bằng **JWT**.
- Lưu trữ dữ liệu tài chính bền vững bằng hệ quản trị cơ sở dữ liệu **PostgreSQL**.
- Hỗ trợ quản lý đầy đủ các khoản thu nhập, chi tiêu và danh mục giao dịch.
- Cung cấp các API thống kê giúp người dùng theo dõi tình hình tài chính theo thời gian.

---

## 3. Đối tượng sử dụng

- Cá nhân muốn theo dõi thu nhập và chi tiêu hằng ngày.
- Người dùng muốn phân loại các khoản thu/chi theo từng danh mục cụ thể (ăn uống, đi lại, lương, thưởng,...).
- Người dùng muốn xem tổng quan tình hình tài chính theo ngày, tháng hoặc khoảng thời gian tùy chọn.

---

## 4. Các chức năng chính

Hệ thống được thiết kế theo 5 nhóm chức năng cốt lõi:

| STT | Nhóm chức năng | Mô tả chi tiết |
| :-: | :--- | :--- |
| 1 | **Authentication** | Đăng ký tài khoản, đăng nhập, xác thực người dùng bằng JWT |
| 2 | **User Management** | Xem và cập nhật thông tin tài khoản cá nhân |
| 3 | **Category Management** | Tạo, xem, sửa, xóa danh mục thu nhập và chi tiêu |
| 4 | **Transaction Management** | Ghi nhận, chỉnh sửa, xóa, tìm kiếm và lọc giao dịch |
| 5 | **Statistics** | Thống kê tổng thu, tổng chi, số dư và báo cáo theo tháng |

---

## 5. Công nghệ sử dụng

- **Ngôn ngữ & Framework:** Python, FastAPI
- **Cơ sở dữ liệu:** PostgreSQL
- **ORM & Migration:** SQLAlchemy, Alembic
- **Xác thực & Kiểm tra dữ liệu:** JWT (JSON Web Token), Pydantic
- **Kiểm thử (Testing):** Pytest, HTTPX
- **Công cụ phát triển:** PyCharm, uv, Git, GitHub

---

## 6. Cấu trúc thư mục dự án

```text
personal-finance-management/
│
├── app/                         # Mã nguồn chính của ứng dụng
│   ├── main.py                  # Điểm khởi chạy FastAPI, đăng ký routers
│   │
│   ├── core/                    # Cấu hình và thành phần dùng chung
│   │   ├── config.py            # Đọc cấu hình ứng dụng từ biến môi trường
│   │   └── security.py          # Hash mật khẩu, tạo và xác minh JWT
│   │
│   ├── db/                      # Kết nối và làm việc với database
│   │   ├── database.py          # Tạo engine, Session và dependency DB
│   │   └── base.py              # Tập hợp metadata/model cho Alembic
│   │
│   ├── models/                  # SQLAlchemy models – ánh xạ các bảng DB
│   │   ├── __init__.py
│   │   ├── user.py              # Bảng users
│   │   ├── category.py          # Bảng categories
│   │   └── transaction.py       # Bảng transactions
│   │
│   ├── schemas/                 # Pydantic schemas – định dạng request/response
│   │   ├── __init__.py
│   │   ├── user.py              # Dữ liệu đăng ký, đăng nhập, thông tin user
│   │   ├── category.py          # Dữ liệu tạo, cập nhật, trả về category
│   │   └── transaction.py       # Dữ liệu tạo, cập nhật, trả về transaction
│   │
│   ├── routers/                 # Các nhóm API endpoint
│   │   ├── __init__.py
│   │   ├── auth.py              # Đăng ký, đăng nhập, xác thực
│   │   ├── users.py             # API thông tin người dùng
│   │   ├── categories.py        # CRUD danh mục
│   │   ├── transactions.py      # CRUD và lọc giao dịch
│   │   └── statistics.py        # API thống kê thu chi
│   │
│   ├── services/                # Xử lý nghiệp vụ, tách khỏi router
│   │   ├── __init__.py
│   │   ├── auth_service.py        # Logic nghiệp vụ xác thực người dùng
│   │   ├── category_service.py    # Logic nghiệp vụ danh mục
│   │   ├── transaction_service.py # Logic nghiệp vụ giao dịch
│   │   └── statistics_service.py  # Logic tính toán thống kê
│   │
│   └── dependencies/            # Dependencies dùng chung cho API
│       ├── __init__.py
│       └── auth.py              # Lấy user hiện tại từ JWT
│
├── alembic/                     # Lịch sử thay đổi cấu trúc database
│   ├── versions/                # Các file migration được Alembic tạo
│   └── env.py                   # Cấu hình Alembic
│
├── tests/                       # Kiểm thử tự động
│   ├── conftest.py              # Fixture và cấu hình dùng chung
│   ├── test_auth.py             # Kiểm thử đăng ký/đăng nhập
│   ├── test_categories.py       # Kiểm thử API danh mục
│   ├── test_transactions.py     # Kiểm thử API giao dịch
│   └── test_statistics.py       # Kiểm thử API thống kê
│
├── .env                         # Biến môi trường riêng (không đưa lên Git)
├── .env.example                 # Mẫu các biến môi trường cần thiết
├── .gitignore                   # Những file/thư mục Git không theo dõi
├── alembic.ini                  # Cấu hình Alembic
├── pyproject.toml               # Khai báo project và dependencies cho uv
├── uv.lock                      # Khóa phiên bản dependencies do uv quản lý
└── README.md                    # Giới thiệu, cách cài đặt và chạy dự án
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

3. **Khởi tạo bảng dữ liệu với Alembic (làm 1 lần):**
   ```bash
   uv run alembic upgrade head
   ```

4. **Chạy server phát triển:**
   ```bash
   uv run uvicorn app.main:app --reload
   ```

5. **Kiểm thử API:**
   - Truy cập Swagger UI tại: `http://127.0.0.1:8000/docs`
   - Chạy bộ kiểm thử tự động:
     ```bash
     uv run pytest
     ```
