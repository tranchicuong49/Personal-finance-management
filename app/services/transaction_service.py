"""Xử lý nghiệp vụ quản lý giao dịch thu chi."""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.transaction import TransactionCreate
from app.services.category_service import get_category_by_id


class TransactionCategoryNotFoundError(Exception):
    """Ngoại lệ phát sinh khi danh mục không tồn tại hoặc không thuộc về user."""


class TransactionCategoryTypeMismatchError(Exception):
    """Ngoại lệ phát sinh khi loại giao dịch không khớp với loại danh mục (BR-11)."""


def create_transaction(
    db: Session,
    current_user: User,
    data: TransactionCreate,
) -> Transaction:
    """Tạo mới một giao dịch thu/chi thuộc về người dùng hiện tại (UC-11)."""
    category = get_category_by_id(db, current_user, data.category_id)
    if category is None:
        raise TransactionCategoryNotFoundError("Không tìm thấy danh mục")

    if category.type != data.type:
        raise TransactionCategoryTypeMismatchError(
            "Loại giao dịch không khớp với loại danh mục"
        )

    transaction = Transaction(
        user_id=current_user.id,
        category_id=category.id,
        amount=data.amount,
        type=data.type,
        description=data.description,
        transaction_date=data.transaction_date,
    )
    db.add(transaction)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        latest_category = get_category_by_id(db, current_user, data.category_id)
        if latest_category is not None and latest_category.type != data.type:
            raise TransactionCategoryTypeMismatchError(
                "Loại giao dịch không khớp với loại danh mục"
            ) from exc
        raise TransactionCategoryNotFoundError("Không tìm thấy danh mục") from exc

    db.refresh(transaction)
    return transaction
