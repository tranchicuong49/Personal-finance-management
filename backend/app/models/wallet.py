"""Định nghĩa bảng Wallet lưu danh sách ví/nguồn tiền của người dùng."""

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    false,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.user import User


class Wallet(Base):
    """SQLAlchemy model ánh xạ bảng wallets (Nhóm 6: Wallet Management)."""

    __tablename__ = "wallets"
    __table_args__ = (
        CheckConstraint(
            "type IN ('cash', 'bank', 'ewallet', 'credit', 'other')",
            name="ck_wallets_type",
        ),
        CheckConstraint(
            "initial_balance >= 0",
            name="ck_wallets_initial_balance_non_negative",
        ),
        UniqueConstraint("user_id", "name", name="uq_wallets_user_name"),
        UniqueConstraint("id", "user_id", name="uq_wallets_id_user"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    initial_balance: Mapped[Decimal] = mapped_column(
        Numeric(15, 2),
        nullable=False,
        default=Decimal("0.00"),
        server_default=text("0.00"),
    )
    icon: Mapped[str | None] = mapped_column(String(50), nullable=True)
    color: Mapped[str | None] = mapped_column(String(20), nullable=True)
    is_archived: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=false(),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    user: Mapped["User"] = relationship("User")

    @property
    def current_balance(self) -> Decimal:
        """Số dư hiện tại của ví (mặc định bằng initial_balance nếu chưa gán giá trị tổng hợp động)."""
        computed = getattr(self, "_current_balance", None)
        if computed is not None:
            return computed
        return self.initial_balance

    @current_balance.setter
    def current_balance(self, value: Decimal) -> None:
        self._current_balance = value
