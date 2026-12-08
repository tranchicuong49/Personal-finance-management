"""API đăng ký, đăng nhập và xác thực người dùng."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.user import (
    MessageResponse,
    TokenResponse,
    UserChangePassword,
    UserLogin,
    UserRegister,
    UserResponse,
)
from app.services.auth_service import change_password, login_user, register_user

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Đăng ký tài khoản mới (UC-01)",
)
def register(
    user_in: UserRegister,
    db: Session = Depends(get_db),
) -> UserResponse:
    """Tiếp nhận yêu cầu đăng ký và trả về thông tin người dùng vừa tạo."""
    return register_user(db, user_in)


@router.post(
    "/login",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Đăng nhập tài khoản (UC-02)",
)
def login(
    credentials: UserLogin,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Tiếp nhận username/email và mật khẩu, trả về JWT Access Token."""
    return login_user(db, credentials)


@router.post(
    "/change-password",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Đổi mật khẩu tài khoản (UC-05)",
)
def change_user_password(
    data: UserChangePassword,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Đổi mật khẩu cho người dùng đang đăng nhập sau khi xác thực JWT."""
    return change_password(db, current_user, data)
