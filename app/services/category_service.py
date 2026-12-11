"""Xử lý nghiệp vụ quản lý danh mục thu chi."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.category import Category
from app.models.user import User
from app.schemas.category import CategoryCreate


class CategoryAlreadyExistsError(Exception):
    """Ngoại lệ phát sinh khi danh mục cùng tên và loại đã tồn tại với user."""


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
