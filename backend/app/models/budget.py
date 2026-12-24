"""Định nghĩa bảng Budget lưu hạn mức ngân sách chi tiêu hằng tháng theo danh mục."""

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.category import Category
    from app.models.user import User


class Budget(Base):
    """SQLAlchemy model ánh xạ bảng budgets (Nhóm 7: Budget Management)."""

    __tablename__ = "budgets"
    __table_args__ = (
        CheckConstraint(
            "category_type = 'expense'",
            name="ck_budgets_category_type_expense",
        ),
        CheckConstraint(
            "limit_amount > 0",
            name="ck_budgets_limit_amount_positive",
        ),
        CheckConstraint(
            "year >= 1900 AND year <= 2100",
            name="ck_budgets_year_range",
        ),
        CheckConstraint(
            "month >= 1 AND month <= 12",
            name="ck_budgets_month_range",
        ),
        UniqueConstraint(
            "user_id",
            "category_id",
            "year",
            "month",
            name="uq_budgets_user_category_year_month",
        ),
        ForeignKeyConstraint(
            ["category_id", "user_id", "category_type"],
            ["categories.id", "categories.user_id", "categories.type"],
            name="fk_budgets_category_user_type",
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )
    category_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    category_type: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        default="expense",
        server_default=text("'expense'"),
    )
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    month: Mapped[int] = mapped_column(Integer, nullable=False)
    limit_amount: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    user: Mapped["User"] = relationship("User")
    category: Mapped["Category"] = relationship("Category", overlaps="user")
