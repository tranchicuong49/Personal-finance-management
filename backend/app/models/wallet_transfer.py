"""Định nghĩa bảng WalletTransfer lưu giao dịch chuyển tiền nội bộ giữa các ví."""

from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    Numeric,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.wallet import Wallet


class WalletTransfer(Base):
    """SQLAlchemy model ánh xạ bảng wallet_transfers (UC-28)."""

    __tablename__ = "wallet_transfers"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_wallet_transfers_amount_positive"),
        CheckConstraint(
            "from_wallet_id <> to_wallet_id",
            name="ck_wallet_transfers_different_wallets",
        ),
        ForeignKeyConstraint(
            ["from_wallet_id", "user_id"],
            ["wallets.id", "wallets.user_id"],
            name="fk_wallet_transfers_from_wallet_user",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["to_wallet_id", "user_id"],
            ["wallets.id", "wallets.user_id"],
            name="fk_wallet_transfers_to_wallet_user",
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
    from_wallet_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    to_wallet_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    transfer_date: Mapped[date] = mapped_column(Date, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    user: Mapped["User"] = relationship("User")
    from_wallet: Mapped["Wallet"] = relationship(
        "Wallet",
        foreign_keys=[from_wallet_id],
        overlaps="user",
    )
    to_wallet: Mapped["Wallet"] = relationship(
        "Wallet",
        foreign_keys=[to_wallet_id],
        overlaps="user,from_wallet",
    )
