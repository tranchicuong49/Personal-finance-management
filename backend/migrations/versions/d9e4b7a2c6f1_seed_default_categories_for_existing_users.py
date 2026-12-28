"""seed default categories for existing users

Revision ID: d9e4b7a2c6f1
Revises: c3a8d2f4b1e6
Create Date: 2026-12-29 03:03:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd9e4b7a2c6f1'
down_revision: Union[str, Sequence[str], None] = 'c3a8d2f4b1e6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

DEFAULT_CATEGORIES: tuple[tuple[str, str], ...] = (
    # 10 danh mục Chi tiêu phổ biến
    ("Ăn uống", "expense"),
    ("Di chuyển", "expense"),
    ("Nhà ở", "expense"),
    ("Hóa đơn & Tiện ích", "expense"),
    ("Mua sắm", "expense"),
    ("Sức khỏe", "expense"),
    ("Giáo dục", "expense"),
    ("Giải trí & Du lịch", "expense"),
    ("Quà tặng & Hiếu hỉ", "expense"),
    ("Chi tiêu khác", "expense"),
    # 5 danh mục Thu nhập phổ biến
    ("Lương", "income"),
    ("Thưởng & Phụ cấp", "income"),
    ("Kinh doanh & Freelance", "income"),
    ("Đầu tư & Tiền lãi", "income"),
    ("Thu nhập khác", "income"),
)


def upgrade() -> None:
    """Bổ sung các danh mục mặc định còn thiếu cho toàn bộ tài khoản đã tạo trước đó."""
    conn = op.get_bind()
    insert_sql = sa.text(
        """
        INSERT INTO categories (user_id, name, type)
        SELECT u.id, CAST(:cat_name AS VARCHAR(100)), CAST(:cat_type AS VARCHAR(10))
        FROM users u
        WHERE NOT EXISTS (
            SELECT 1
            FROM categories c
            WHERE c.user_id = u.id
              AND LOWER(TRIM(c.name)) = LOWER(CAST(:cat_name AS VARCHAR(100)))
              AND c.type = CAST(:cat_type AS VARCHAR(10))
        )
        """
    )
    for cat_name, cat_type in DEFAULT_CATEGORIES:
        conn.execute(insert_sql, {"cat_name": cat_name, "cat_type": cat_type})


def downgrade() -> None:
    """Không tự ý xóa danh mục người dùng khi downgrade để bảo toàn dữ liệu giao dịch."""
    pass
