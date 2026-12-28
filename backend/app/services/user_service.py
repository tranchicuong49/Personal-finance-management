"""Xử lý nghiệp vụ quản lý thông tin hồ sơ người dùng (UC-23)."""

from sqlalchemy.orm import Session

from app.models.user import User


def update_full_name(
    db: Session,
    current_user: User,
    new_full_name: str,
) -> User:
    """Cập nhật tên hiển thị (full_name) cho người dùng hiện tại; username và email cố định (UC-23, BR-19)."""
    if new_full_name == current_user.full_name:
        return current_user

    current_user.full_name = new_full_name
    db.add(current_user)
    db.commit()
    db.refresh(current_user)
    return current_user
