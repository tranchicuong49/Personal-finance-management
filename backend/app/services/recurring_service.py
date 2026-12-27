"""Xử lý nghiệp vụ quản lý các mẫu giao dịch định kỳ tự động (UC-33, UC-34)."""

from datetime import date
from typing import Any, Literal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.recurring_transaction import RecurringTransaction
from app.models.user import User
from app.models.wallet import Wallet
from app.schemas.recurring import (
    RecurringCreate,
    RecurringFrequency,
    RecurringListResponse,
    RecurringResponse,
)
from app.services.category_service import get_category_by_id


class RecurringInvalidDateRangeError(Exception):
    """Ngoại lệ phát sinh khi end_date nhỏ hơn start_date (BR-31)."""


class RecurringCategoryNotFoundError(Exception):
    """Ngoại lệ phát sinh khi danh mục không tồn tại hoặc không thuộc về user (BR-01, BR-11)."""


class RecurringCategoryTypeMismatchError(Exception):
    """Ngoại lệ phát sinh khi loại mẫu định kỳ không khớp với loại danh mục (BR-11)."""


class RecurringWalletNotFoundError(Exception):
    """Ngoại lệ phát sinh khi ví không tồn tại hoặc không thuộc về user (BR-01, BR-11)."""


def _verify_user_wallet(
    db: Session,
    current_user: User,
    wallet_id: int | None,
) -> None:
    """Kiểm tra ví tồn tại và thuộc quyền sở hữu của user hiện tại."""
    if wallet_id is None:
        return
    stmt = select(Wallet.id).where(
        Wallet.id == wallet_id,
        Wallet.user_id == current_user.id,
    )
    if db.scalar(stmt) is None:
        raise RecurringWalletNotFoundError("Không tìm thấy ví")


def create_recurring_rule(
    db: Session,
    current_user: User,
    data: RecurringCreate,
) -> RecurringTransaction:
    """Tạo mới một mẫu giao dịch định kỳ tự động cho người dùng hiện tại (UC-33)."""
    if data.end_date is not None and data.end_date < data.start_date:
        raise RecurringInvalidDateRangeError("end_date không được nhỏ hơn start_date")

    category = get_category_by_id(db, current_user, data.category_id)
    if category is None:
        raise RecurringCategoryNotFoundError("Không tìm thấy danh mục")

    if category.type != data.type:
        raise RecurringCategoryTypeMismatchError(
            "Loại giao dịch định kỳ không khớp với loại danh mục"
        )

    _verify_user_wallet(db, current_user, data.wallet_id)

    rule = RecurringTransaction(
        user_id=current_user.id,
        category_id=category.id,
        wallet_id=data.wallet_id,
        amount=data.amount,
        type=data.type,
        description=data.description,
        frequency=data.frequency,
        start_date=data.start_date,
        end_date=data.end_date,
        next_run_date=data.start_date,
        last_run_date=None,
        is_active=True,
    )
    db.add(rule)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if data.wallet_id is not None:
            _verify_user_wallet(db, current_user, data.wallet_id)
        latest_cat = get_category_by_id(db, current_user, data.category_id)
        if latest_cat is not None and latest_cat.type != data.type:
            raise RecurringCategoryTypeMismatchError(
                "Loại giao dịch định kỳ không khớp với loại danh mục"
            ) from exc
        raise RecurringCategoryNotFoundError("Không tìm thấy danh mục") from exc

    db.refresh(rule)
    return rule


def get_recurring_rules(
    db: Session,
    current_user: User,
    *,
    is_active: bool | None = None,
    tx_type: Literal["income", "expense"] | None = None,
    frequency: RecurringFrequency | None = None,
    due_only: bool = False,
) -> RecurringListResponse:
    """Lấy danh sách mẫu giao dịch định kỳ của user, ưu tiên lịch đang chạy và sắp đến hạn lên đầu (UC-34)."""
    today = date.today()
    conditions: list[Any] = [RecurringTransaction.user_id == current_user.id]

    if is_active is not None:
        conditions.append(RecurringTransaction.is_active == is_active)
    if tx_type is not None:
        conditions.append(RecurringTransaction.type == tx_type)
    if frequency is not None:
        conditions.append(RecurringTransaction.frequency == frequency)
    if due_only:
        conditions.append(RecurringTransaction.is_active.is_(True))
        conditions.append(RecurringTransaction.next_run_date <= today)

    stmt = (
        select(RecurringTransaction)
        .where(*conditions)
        .order_by(
            RecurringTransaction.is_active.desc(),
            RecurringTransaction.next_run_date.asc(),
            RecurringTransaction.id.asc(),
        )
    )
    rules = list(db.scalars(stmt).all())

    active_count = sum(1 for r in rules if r.is_active)
    due_count = sum(1 for r in rules if r.is_active and r.next_run_date <= today)

    return RecurringListResponse(
        total=len(rules),
        active_count=active_count,
        due_count=due_count,
        items=[RecurringResponse.model_validate(r) for r in rules],
    )


def get_recurring_rule_by_id(
    db: Session,
    current_user: User,
    recurring_id: int,
) -> RecurringTransaction | None:
    """Tìm một mẫu giao dịch định kỳ theo ID thuộc về chính người dùng hiện tại (UC-34)."""
    stmt = select(RecurringTransaction).where(
        RecurringTransaction.id == recurring_id,
        RecurringTransaction.user_id == current_user.id,
    )
    return db.scalars(stmt).first()
