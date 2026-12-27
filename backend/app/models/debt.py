"""Định nghĩa bảng Debt và DebtPayment phục vụ quản lý Sổ nợ (Đi vay & Cho vay)."""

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
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.wallet import Wallet


class Debt(Base):
    """SQLAlchemy model ánh xạ bảng debts (Nhóm 9: Debt Management)."""

    __tablename__ = "debts"
    __table_args__ = (
        CheckConstraint("type IN ('lend', 'borrow')", name="ck_debts_type"),
        CheckConstraint(
            "principal_amount > 0",
            name="ck_debts_principal_amount_positive",
        ),
        CheckConstraint("status IN ('ongoing', 'settled')", name="ck_debts_status"),
        CheckConstraint(
            "due_date IS NULL OR due_date >= start_date",
            name="ck_debts_date_range",
        ),
        UniqueConstraint("id", "user_id", name="uq_debts_id_user"),
        ForeignKeyConstraint(
            ["wallet_id", "user_id"],
            ["wallets.id", "wallets.user_id"],
            name="fk_debts_wallet_user",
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
    wallet_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    person_name: Mapped[str] = mapped_column(String(100), nullable=False)
    type: Mapped[str] = mapped_column(String(10), nullable=False)
    principal_amount: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(15),
        nullable=False,
        default="ongoing",
        server_default=text("'ongoing'"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    user: Mapped["User"] = relationship("User")
    wallet: Mapped["Wallet | None"] = relationship("Wallet", overlaps="user")
    payments: Mapped[list["DebtPayment"]] = relationship(
        "DebtPayment",
        back_populates="debt",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="DebtPayment.payment_date.asc(), DebtPayment.id.asc()",
        overlaps="user",
    )


class DebtPayment(Base):
    """SQLAlchemy model ánh xạ bảng debt_payments lưu lịch sử trả nợ từng đợt."""

    __tablename__ = "debt_payments"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_debt_payments_amount_positive"),
        ForeignKeyConstraint(
            ["debt_id", "user_id"],
            ["debts.id", "debts.user_id"],
            name="fk_debt_payments_debt_user",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["wallet_id", "user_id"],
            ["wallets.id", "wallets.user_id"],
            name="fk_debt_payments_wallet_user",
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    debt_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )
    wallet_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    payment_date: Mapped[date] = mapped_column(Date, nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    user: Mapped["User"] = relationship("User", overlaps="payments")
    debt: Mapped["Debt"] = relationship(
        "Debt",
        back_populates="payments",
        overlaps="user",
    )
    wallet: Mapped["Wallet | None"] = relationship("Wallet", overlaps="user,debt,payments")
