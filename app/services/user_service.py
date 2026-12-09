"""Xử lý nghiệp vụ quản lý thông tin hồ sơ người dùng."""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.user import User
from app.services.auth_service import get_user_by_username


class UsernameAlreadyExistsError(Exception):
    """Ngoại lệ phát sinh khi username mới đã được người dùng khác sử dụng."""


def update_username(
    db: Session,
    current_user: User,
    new_username: str,
) -> User:
    """Cập nhật username cho người dùng hiện tại (UC-23)."""
    if new_username == current_user.username:
        return current_user

    existing_user = get_user_by_username(db, new_username)
    if existing_user is not None and existing_user.id != current_user.id:
        raise UsernameAlreadyExistsError("Username đã tồn tại")

    current_user.username = new_username
    db.add(current_user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise UsernameAlreadyExistsError("Username đã tồn tại") from exc

    db.refresh(current_user)
    return current_user
