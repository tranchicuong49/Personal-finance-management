"""Xử lý nghiệp vụ xác thực người dùng."""

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User
from app.schemas.user import (
    MessageResponse,
    TokenResponse,
    UserChangePassword,
    UserCreate,
    UserLogin,
    UserResponse,
)


def get_user_by_id(db: Session, user_id: int) -> User | None:
    """Tìm một User trong bảng users theo id."""
    stmt = select(User).where(User.id == user_id)
    return db.scalar(stmt)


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


def get_user_by_username_or_email(db: Session, identifier: str) -> User | None:
    """Tìm một User theo username hoặc email."""
    stmt = select(User).where(
        or_(User.username == identifier, User.email == identifier)
    )
    return db.scalar(stmt)


def login_user(db: Session, credentials: UserLogin) -> TokenResponse:
    """Xử lý nghiệp vụ đăng nhập và cấp JWT Access Token (UC-02)."""
    auth_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Thông tin đăng nhập không chính xác",
        headers={"WWW-Authenticate": "Bearer"},
    )

    user = get_user_by_username_or_email(db, credentials.username_or_email)
    if user is None or not verify_password(credentials.password, user.password_hash):
        raise auth_error

    access_token = create_access_token(subject=user.id)
    return TokenResponse(access_token=access_token, token_type="bearer")


def change_password(
    db: Session,
    current_user: User,
    data: UserChangePassword,
) -> MessageResponse:
    """Xử lý nghiệp vụ đổi mật khẩu cho người dùng đang đăng nhập (UC-05)."""
    if not verify_password(data.current_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Mật khẩu hiện tại không chính xác",
        )

    if verify_password(data.new_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Mật khẩu mới không được trùng với mật khẩu hiện tại",
        )

    current_user.password_hash = hash_password(data.new_password)
    db.add(current_user)
    db.commit()
    db.refresh(current_user)
    return MessageResponse(message="Đổi mật khẩu thành công")
