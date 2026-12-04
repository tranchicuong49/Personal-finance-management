"""Xử lý nghiệp vụ xác thực người dùng."""

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.user import User
from app.schemas.user import UserCreate, UserResponse


def get_user_by_username(db: Session, username: str) -> User | None:
    """Tìm một User trong bảng users theo username."""
    stmt = select(User).where(User.username == username)
    return db.scalar(stmt)


def get_user_by_email(db: Session, email: str) -> User | None:
    """Tìm một User trong bảng users theo email."""
    stmt = select(User).where(User.email == email)
    return db.scalar(stmt)


def register_user(db: Session, user_in: UserCreate) -> UserResponse:
    """Xử lý nghiệp vụ đăng ký tài khoản mới (UC-01)."""
    if get_user_by_username(db, user_in.username) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username đã tồn tại",
        )

    if get_user_by_email(db, str(user_in.email)) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email đã tồn tại",
        )

    user = User(
        username=user_in.username,
        email=str(user_in.email),
        password_hash=hash_password(user_in.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return UserResponse.model_validate(user)
