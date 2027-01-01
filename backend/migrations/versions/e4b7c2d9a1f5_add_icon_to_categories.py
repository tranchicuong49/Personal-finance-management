"""add icon column to categories and backfill default icons

Revision ID: e4b7c2d9a1f5
Revises: d9e4b7a2c6f1
Create Date: 2027-01-01 18:20:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "e4b7c2d9a1f5"
down_revision: Union[str, Sequence[str], None] = "d9e4b7a2c6f1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

DEFAULT_CATEGORY_ICONS: tuple[tuple[str, str], ...] = (
    ("Ăn uống", "utensils"),
    ("Di chuyển", "car"),
    ("Nhà ở", "home"),
    ("Hóa đơn & Tiện ích", "zap"),
    ("Mua sắm", "shopping-bag"),
    ("Sức khỏe", "heart-pulse"),
    ("Giáo dục", "graduation-cap"),
    ("Giải trí & Du lịch", "gamepad-2"),
    ("Quà tặng & Hiếu hỉ", "gift"),
    ("Chi tiêu khác", "layers"),
    ("Lương", "banknote"),
    ("Thưởng & Phụ cấp", "award"),
    ("Kinh doanh & Freelance", "briefcase"),
    ("Đầu tư & Tiền lãi", "trending-up"),
    ("Thu nhập khác", "coins"),
)


def upgrade() -> None:
    """Thêm cột icon cho bảng categories và gán sẵn icon chuẩn cho các danh mục mặc định."""
    op.add_column(
        "categories",
        sa.Column(
            "icon",
            sa.String(length=50),
            nullable=False,
            server_default="tag",
        ),
    )

    conn = op.get_bind()
    update_default_sql = sa.text(
        """
        UPDATE categories
        SET icon = CAST(:icon_key AS VARCHAR(50))
        WHERE LOWER(TRIM(name)) = LOWER(CAST(:cat_name AS VARCHAR(100)))
        """
    )
    for cat_name, icon_key in DEFAULT_CATEGORY_ICONS:
        conn.execute(
            update_default_sql,
            {"cat_name": cat_name, "icon_key": icon_key},
        )

    # Gợi ý tự động cho một số danh mục tự tạo phổ biến đã tồn tại (VD: Đi bơi, Gym, Cà phê)
    keyword_fallbacks: tuple[tuple[str, str], ...] = (
        ("%bơi%", "swim"),
        ("%cầu lông%", "racket"),
        ("%bóng%", "ball"),
        ("%gym%", "dumbbell"),
        ("%cà phê%", "coffee"),
        ("%trà sữa%", "coffee"),
    )
    keyword_sql = sa.text(
        """
        UPDATE categories
        SET icon = CAST(:icon_key AS VARCHAR(50))
        WHERE icon = 'tag'
          AND LOWER(name) LIKE CAST(:pattern AS VARCHAR(100))
        """
    )
    for pattern, icon_key in keyword_fallbacks:
        conn.execute(keyword_sql, {"pattern": pattern, "icon_key": icon_key})


def downgrade() -> None:
    """Gỡ cột icon khỏi bảng categories."""
    op.drop_column("categories", "icon")
