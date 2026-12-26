"""Xử lý nghiệp vụ quản lý danh mục thu chi."""

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.budget import Budget
from app.models.category import Category
from app.models.recurring_transaction import RecurringTransaction
from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.category import CategoryCreate, CategoryUpdate


class CategoryAlreadyExistsError(Exception):
    """Ngoại lệ phát sinh khi danh mục cùng tên và loại đã tồn tại với user."""


class CategoryTypeInUseError(Exception):
    """Ngoại lệ phát sinh khi đổi loại danh mục đã có giao dịch tham chiếu (BR-22)."""


class CategoryInUseError(Exception):
    """Ngoại lệ phát sinh khi xóa danh mục đang có giao dịch tham chiếu (BR-08)."""


def category_has_transactions(db: Session, category_id: int) -> bool:
    """Kiểm tra danh mục có đang được giao dịch hoặc ngân sách nào tham chiếu hay không."""
    tx_count_stmt = (
        select(func.count())
        .select_from(Transaction)
        .where(Transaction.category_id == category_id)
    )
    if (db.scalar(tx_count_stmt) or 0) > 0:
        return True

    budget_count_stmt = (
        select(func.count())
        .select_from(Budget)
        .where(Budget.category_id == category_id)
    )
    if (db.scalar(budget_count_stmt) or 0) > 0:
        return True

    recurring_count_stmt = (
        select(func.count())
        .select_from(RecurringTransaction)
        .where(RecurringTransaction.category_id == category_id)
    )
    return (db.scalar(recurring_count_stmt) or 0) > 0


def create_category(
    db: Session,
    current_user: User,
    data: CategoryCreate,
) -> Category:
    """Tạo mới một danh mục thu/chi thuộc về người dùng hiện tại (UC-06)."""
    stmt = select(Category).where(
        Category.user_id == current_user.id,
        Category.name == data.name,
        Category.type == data.type,
    )
    if db.scalar(stmt) is not None:
        raise CategoryAlreadyExistsError("Danh mục đã tồn tại")

    category = Category(
        user_id=current_user.id,
        name=data.name,
        type=data.type,
    )
    db.add(category)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise CategoryAlreadyExistsError("Danh mục đã tồn tại") from exc

    db.refresh(category)
    return category


def get_categories(
    db: Session,
    current_user: User,
) -> list[Category]:
    """Lấy danh sách danh mục thuộc về người dùng hiện tại, sắp xếp theo id tăng dần (UC-07)."""
    stmt = (
        select(Category)
        .where(Category.user_id == current_user.id)
        .order_by(Category.id.asc())
    )
    return list(db.scalars(stmt).all())


def get_category_by_id(
    db: Session,
    current_user: User,
    category_id: int,
) -> Category | None:
    """Tìm danh mục theo id thuộc về chính người dùng hiện tại (UC-08)."""
    stmt = select(Category).where(
        Category.id == category_id,
        Category.user_id == current_user.id,
    )
    return db.scalars(stmt).first()


def update_category(
    db: Session,
    current_user: User,
    category_id: int,
    data: CategoryUpdate,
) -> Category | None:
    """Cập nhật tên và/hoặc loại danh mục thuộc về người dùng hiện tại (UC-09)."""
    category = get_category_by_id(db, current_user, category_id)
    if category is None:
        return None

    updates = data.model_dump(exclude_unset=True)
    new_name = updates.get("name", category.name)
    new_type = updates.get("type", category.type)

    if new_name == category.name and new_type == category.type:
        return category

    if new_type != category.type and category_has_transactions(db, category.id):
        raise CategoryTypeInUseError(
            "Không thể thay đổi loại danh mục khi đã có giao dịch sử dụng"
        )

    dup_stmt = select(Category).where(
        Category.user_id == current_user.id,
        Category.name == new_name,
        Category.type == new_type,
        Category.id != category.id,
    )
    if db.scalar(dup_stmt) is not None:
        raise CategoryAlreadyExistsError("Danh mục đã tồn tại")

    category.name = new_name
    category.type = new_type
    db.add(category)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        err_text = str(exc)
        if (
            "fk_transactions_category_user_type" in err_text
            or "fk_budgets_category_user_type" in err_text
            or "fk_recurring_transactions_category_user_type" in err_text
        ):
            raise CategoryTypeInUseError(
                "Không thể thay đổi loại danh mục khi đã có dữ liệu sử dụng"
            ) from exc
        raise CategoryAlreadyExistsError("Danh mục đã tồn tại") from exc

    db.refresh(category)
    return category


def delete_category(
    db: Session,
    current_user: User,
    category_id: int,
) -> bool:
    """Xóa vĩnh viễn danh mục thuộc về người dùng hiện tại nếu chưa có giao dịch sử dụng (UC-10)."""
    category = get_category_by_id(db, current_user, category_id)
    if category is None:
        return False

    if category_has_transactions(db, category.id):
        raise CategoryInUseError(
            "Không thể xóa danh mục đang có giao dịch sử dụng"
        )

    db.delete(category)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise CategoryInUseError(
            "Không thể xóa danh mục đang có giao dịch sử dụng"
        ) from exc

    return True
