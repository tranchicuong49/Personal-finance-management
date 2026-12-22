"""Xử lý nghiệp vụ quản lý giao dịch thu chi."""

import csv
from datetime import date
from decimal import Decimal
import io
from typing import Any, Literal

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.category import Category
from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.transaction import TransactionCreate, TransactionUpdate
from app.services.category_service import get_category_by_id

CSV_DANGEROUS_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
CSV_EXPORT_HEADERS = [
    "id",
    "transaction_date",
    "type",
    "category_id",
    "category_name",
    "amount",
    "description",
    "created_at",
]


class TransactionNotFoundError(Exception):
    """Ngoại lệ phát sinh khi giao dịch không tồn tại hoặc không thuộc về user."""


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


def _escape_like_pattern(raw_keyword: str) -> str:
    """Escape các ký tự đại diện SQL LIKE (\\, %, _) để tìm kiếm chuỗi nguyên bản."""
    return (
        raw_keyword.replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_")
    )


def _build_transaction_conditions(
    current_user: User,
    *,
    date_from: date | None = None,
    date_to: date | None = None,
    tx_type: Literal["income", "expense"] | None = None,
    category_id: int | None = None,
    min_amount: Decimal | None = None,
    max_amount: Decimal | None = None,
    keyword: str | None = None,
) -> list[Any]:
    """Xây dựng danh sách điều kiện lọc giao dịch dùng chung cho danh sách và xuất CSV."""
    conditions: list[Any] = [Transaction.user_id == current_user.id]
    if date_from is not None:
        conditions.append(Transaction.transaction_date >= date_from)
    if date_to is not None:
        conditions.append(Transaction.transaction_date <= date_to)
    if tx_type is not None:
        conditions.append(Transaction.type == tx_type)
    if category_id is not None:
        conditions.append(Transaction.category_id == category_id)
    if min_amount is not None:
        conditions.append(Transaction.amount >= min_amount)
    if max_amount is not None:
        conditions.append(Transaction.amount <= max_amount)
    if keyword is not None:
        cleaned_keyword = keyword.strip()
        if cleaned_keyword:
            escaped = _escape_like_pattern(cleaned_keyword)
            conditions.append(
                Transaction.description.ilike(f"%{escaped}%", escape="\\")
            )
    return conditions


def _build_transaction_order(order: Literal["asc", "desc"]) -> tuple[Any, Any]:
    """Tạo mệnh đề sắp xếp giao dịch ổn định theo ngày và id."""
    if order == "asc":
        return (Transaction.transaction_date.asc(), Transaction.id.asc())
    return (Transaction.transaction_date.desc(), Transaction.id.desc())


def _sanitize_csv_text(value: str | None) -> str:
    """Chống CSV Formula Injection khi mở trên Excel bằng cách thêm dấu nháy đơn đầu chuỗi nguy hiểm."""
    if not value:
        return ""
    if value.startswith(CSV_DANGEROUS_PREFIXES):
        return f"'{value}"
    return value


def get_transactions(
    db: Session,
    current_user: User,
    *,
    page: int = 1,
    page_size: int = 20,
    order: Literal["asc", "desc"] = "desc",
    date_from: date | None = None,
    date_to: date | None = None,
    tx_type: Literal["income", "expense"] | None = None,
    category_id: int | None = None,
    min_amount: Decimal | None = None,
    max_amount: Decimal | None = None,
    keyword: str | None = None,
) -> tuple[list[Transaction], int]:
    """Lấy, tìm kiếm và lọc danh sách giao dịch có phân trang của người dùng hiện tại (UC-12 / UC-16)."""
    conditions = _build_transaction_conditions(
        current_user,
        date_from=date_from,
        date_to=date_to,
        tx_type=tx_type,
        category_id=category_id,
        min_amount=min_amount,
        max_amount=max_amount,
        keyword=keyword,
    )

    count_stmt = (
        select(func.count())
        .select_from(Transaction)
        .where(*conditions)
    )
    total = db.scalar(count_stmt) or 0

    order_clauses = _build_transaction_order(order)
    list_stmt = (
        select(Transaction)
        .where(*conditions)
        .order_by(*order_clauses)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = list(db.scalars(list_stmt).all())
    return items, total


def export_transactions_csv(
    db: Session,
    current_user: User,
    *,
    order: Literal["asc", "desc"] = "desc",
    date_from: date | None = None,
    date_to: date | None = None,
    tx_type: Literal["income", "expense"] | None = None,
    category_id: int | None = None,
    min_amount: Decimal | None = None,
    max_amount: Decimal | None = None,
    keyword: str | None = None,
) -> str:
    """Xuất toàn bộ giao dịch thỏa điều kiện lọc của người dùng hiện tại ra chuỗi CSV (UC-37)."""
    conditions = _build_transaction_conditions(
        current_user,
        date_from=date_from,
        date_to=date_to,
        tx_type=tx_type,
        category_id=category_id,
        min_amount=min_amount,
        max_amount=max_amount,
        keyword=keyword,
    )
    order_clauses = _build_transaction_order(order)

    stmt = (
        select(Transaction, Category.name)
        .join(
            Category,
            (Category.id == Transaction.category_id)
            & (Category.user_id == Transaction.user_id),
        )
        .where(*conditions)
        .order_by(*order_clauses)
    )
    rows = db.execute(stmt).all()

    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(CSV_EXPORT_HEADERS)

    for tx, category_name in rows:
        writer.writerow(
            [
                tx.id,
                tx.transaction_date.isoformat(),
                tx.type,
                tx.category_id,
                _sanitize_csv_text(category_name),
                f"{tx.amount:.2f}",
                _sanitize_csv_text(tx.description),
                tx.created_at.isoformat(),
            ]
        )

    return buffer.getvalue()


def get_transaction_by_id(
    db: Session,
    current_user: User,
    transaction_id: int,
) -> Transaction | None:
    """Tìm giao dịch theo id thuộc về chính người dùng hiện tại (UC-13)."""
    stmt = select(Transaction).where(
        Transaction.id == transaction_id,
        Transaction.user_id == current_user.id,
    )
    return db.scalars(stmt).first()


def update_transaction(
    db: Session,
    current_user: User,
    transaction_id: int,
    data: TransactionUpdate,
) -> Transaction:
    """Cập nhật thông tin giao dịch thuộc về người dùng hiện tại (UC-14)."""
    transaction = get_transaction_by_id(db, current_user, transaction_id)
    if transaction is None:
        raise TransactionNotFoundError("Không tìm thấy giao dịch")

    updates = data.model_dump(exclude_unset=True)
    new_category_id = updates.get("category_id", transaction.category_id)
    new_type = updates.get("type", transaction.type)

    if "category_id" in updates or "type" in updates:
        category = get_category_by_id(db, current_user, new_category_id)
        if category is None:
            raise TransactionCategoryNotFoundError("Không tìm thấy danh mục")
        if category.type != new_type:
            raise TransactionCategoryTypeMismatchError(
                "Loại giao dịch không khớp với loại danh mục"
            )

    for field_name, value in updates.items():
        setattr(transaction, field_name, value)

    db.add(transaction)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        latest_category = get_category_by_id(db, current_user, new_category_id)
        if latest_category is not None and latest_category.type != new_type:
            raise TransactionCategoryTypeMismatchError(
                "Loại giao dịch không khớp với loại danh mục"
            ) from exc
        raise TransactionCategoryNotFoundError("Không tìm thấy danh mục") from exc

    db.refresh(transaction)
    return transaction


def delete_transaction(
    db: Session,
    current_user: User,
    transaction_id: int,
) -> None:
    """Xóa vĩnh viễn giao dịch thuộc về người dùng hiện tại (Hard Delete, UC-15)."""
    transaction = get_transaction_by_id(db, current_user, transaction_id)
    if transaction is None:
        raise TransactionNotFoundError("Không tìm thấy giao dịch")

    db.delete(transaction)
    db.commit()
