"""Xử lý nghiệp vụ quản lý ví / nguồn tiền của người dùng."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.user import User
from app.models.wallet import Wallet
from app.schemas.wallet import WalletCreate


class WalletAlreadyExistsError(Exception):
    """Ngoại lệ phát sinh khi tên ví đã tồn tại trong tài khoản của user (BR-24)."""


def create_wallet(
    db: Session,
    current_user: User,
    data: WalletCreate,
) -> Wallet:
    """Tạo mới một ví/nguồn tiền thuộc về người dùng hiện tại (UC-24)."""
    stmt = select(Wallet).where(
        Wallet.user_id == current_user.id,
        Wallet.name == data.name,
    )
    if db.scalar(stmt) is not None:
        raise WalletAlreadyExistsError("Ví cùng tên đã tồn tại")

    wallet = Wallet(
        user_id=current_user.id,
        name=data.name,
        type=data.type,
        initial_balance=data.initial_balance,
        icon=data.icon,
        color=data.color,
    )
    db.add(wallet)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise WalletAlreadyExistsError("Ví cùng tên đã tồn tại") from exc

    db.refresh(wallet)
    return wallet
