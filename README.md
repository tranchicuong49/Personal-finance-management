# LYM

**Hệ thống quản lý thu chi cá nhân (Fullstack FastAPI + React TypeScript)**

---

## 1. Giới thiệu & Ý tưởng chính

**LYM** là ứng dụng web quản lý tài chính cá nhân cho phép người dùng ghi nhận, phân loại, tìm kiếm và thống kê trực quan các khoản thu nhập và chi tiêu hằng ngày.

Thay vì ghi chép thủ công rời rạc, người dùng có thể theo dõi dòng tiền, cơ cấu chi tiêu theo danh mục và biến động tài chính theo từng tháng trên giao diện web hiện đại.

---

## 2. Mục tiêu của dự án

- Xây dựng **RESTful API** chuẩn mực với **FastAPI** và **PostgreSQL**.
- Quản lý tài khoản và phiên đăng nhập an toàn cho Web SPA bằng **JWT Access Token** (trong bộ nhớ) kết hợp **Refresh Token (HttpOnly Cookie)**.
- Xây dựng giao diện **Frontend Web (React + TypeScript + Tailwind CSS)** trực quan, sáng sủa, bao phủ trọn vẹn 23 Use Cases.
- Hỗ trợ thống kê tổng thu, tổng chi, số dư và biểu đồ phân bổ thu/chi theo danh mục.

---

## 3. Đối tượng sử dụng

- Cá nhân muốn theo dõi thu nhập và chi tiêu hằng ngày.
- Người dùng muốn phân loại các khoản thu/chi theo từng danh mục cụ thể (ăn uống, đi lại, lương, thưởng,...).
- Người dùng muốn xem báo cáo tổng quan và biểu đồ tài chính theo tháng hoặc toàn thời gian.

---

## 4. Các chức năng chính

Hệ thống được thiết kế theo 5 nhóm chức năng cốt lõi (23 Use Cases):

| STT | Nhóm chức năng | Mô tả chi tiết |
| :-: | :--- | :--- |
| 1 | **Authentication** | Đăng ký, đăng nhập, xác thực JWT, tự động làm mới phiên qua HttpOnly cookie, đăng xuất và đổi mật khẩu |
| 2 | **User Management** | Xem và cập nhật thông tin hồ sơ tài khoản cá nhân |
| 3 | **Category Management** | Tạo, xem danh sách, xem chi tiết, sửa, xóa danh mục thu nhập và chi tiêu |
| 4 | **Transaction Management** | Ghi nhận, xem chi tiết, chỉnh sửa, xóa, phân trang và lọc giao dịch |
| 5 | **Statistics** | Thống kê tổng thu, tổng chi, số dư, báo cáo theo tháng và biểu đồ tỷ trọng theo danh mục |

---

## 5. Công nghệ sử dụng

- **Backend:** Python, FastAPI, Uvicorn, SQLAlchemy, Alembic, PostgreSQL (`psycopg`), Pydantic, Pydantic Settings, `pwdlib` (Argon2), PyJWT
- **Frontend:** React, TypeScript, Vite, Tailwind CSS, React Router, Axios, Recharts, Lucide Icons
- **Kiểm thử (Testing):** Pytest, HTTPX
- **Công cụ phát triển:** PyCharm, uv, Node.js / npm, Git, GitHub

---

## 6. Cấu trúc thư mục dự án

```text
personal-finance-management/
│
├── backend/                     # Phần Backend (FastAPI + PostgreSQL)
│   ├── app/
│   │   ├── main.py              # Điểm khởi chạy FastAPI, CORS và đăng ký routers
│   │   ├── core/                # Cấu hình (.env) và bảo mật (Argon2, JWT, Refresh Token)
│   │   ├── db/                  # SQLAlchemy Base, Engine và SessionLocal
│   │   ├── models/              # Bảng users, refresh_tokens, categories, transactions
│   │   ├── schemas/             # Pydantic schemas kiểm tra request/response
│   │   ├── routers/             # Các nhóm API: auth, users, categories, transactions, statistics
│   │   ├── services/            # Tầng xử lý nghiệp vụ tách biệt khỏi router
│   │   └── dependencies/        # Dependency xác thực JWT (get_current_user)
│   ├── migrations/              # Lịch sử migration cơ sở dữ liệu (Alembic)
│   ├── tests/                   # Bộ kiểm thử tự động (Pytest + HTTPX)
│   ├── .env.example             # Mẫu cấu hình biến môi trường Backend
│   ├── alembic.ini              # Cấu hình Alembic
│   ├── pyproject.toml           # Khai báo dependencies Python cho uv
│   └── uv.lock
│
├── frontend/                    # Phần Frontend Web (React + TypeScript + Vite)
│   ├── src/
│   │   ├── components/          # AppLayout, CategoryIcon, QuickCategoryCreator, MoneyInput, DatePicker, DateRangePicker, ProtectedRoute
│   │   ├── contexts/            # AuthContext & ThemeContext (Light/Dark Mode)
│   │   ├── lib/                 # Axios client, hàm định dạng & bảng màu biểu đồ chartTheme
│   │   ├── pages/               # Login, Register, Dashboard, Wallets, Transactions, Budgets, Recurring, Categories, Profile
│   │   ├── types/               # TypeScript interfaces khớp với API Backend
│   │   ├── App.tsx              # Cấu hình định tuyến React Router
│   │   └── main.tsx             # Điểm khởi chạy ứng dụng React
│   ├── .env.example             # Mẫu biến môi trường Frontend (VITE_API_URL)
│   ├── index.html
│   ├── package.json
│   ├── tsconfig.json
│   └── vite.config.ts
│
├── docs/                        # Tài liệu phân tích & thiết kế hệ thống
│   ├── usecase-final.md         # Đặc tả 23 Use Case, sơ đồ và 22 Business Rules
│   └── database-design.md       # Thiết kế chi tiết CSDL, ràng buộc và ERD
│
├── .gitignore
└── README.md
```

---

## 7. Hướng dẫn cài đặt và chạy dự án

### Yêu cầu môi trường
- Python >= 3.11 & `uv`
- PostgreSQL
- Node.js >= 20 & `npm`

### A. Chạy Backend (`http://localhost:8000`)

1. **Di chuyển vào thư mục `backend` và cài thư viện (làm 1 lần):**
   ```bash
   cd backend
   uv sync
   ```

2. **Cấu hình biến môi trường (làm 1 lần):**
   ```bash
   cp .env.example .env
   ```

3. **Khởi tạo bảng dữ liệu với Alembic (làm 1 lần):**
   ```bash
   uv run alembic upgrade head
   ```

4. **Chạy server Backend:**
   ```bash
   uv run fastapi dev app/main.py
   ```
   - Swagger UI: `http://localhost:8000/docs`
   - Chạy bộ kiểm thử tự động: `uv run pytest -v`

### B. Chạy Frontend (`http://localhost:5173`)

1. **Mở terminal mới, vào thư mục `frontend` và cài thư viện (làm 1 lần):**
   ```bash
   cd frontend
   npm install
   ```

2. **Chạy server phát triển Frontend:**
   ```bash
   npm run dev
   ```
   - Truy cập giao diện web tại: `http://localhost:5173`
