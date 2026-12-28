"""API quản lý thông tin người dùng hiện tại (UC-04, UC-22, UC-23)."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.user import UserResponse, UserUpdate
from app.services.user_service import update_full_name

router = APIRouter(prefix="/users", tags=["Users"])


@router.get(
    "/me",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="Xem hồ sơ cá nhân (UC-04 / UC-22)",
    description="Trả về thông tin tài khoản của người dùng đang đăng nhập từ JWT. UC-22 (View Profile) dùng chung endpoint này với UC-04.",
)
def read_current_user(
    current_user: User = Depends(get_current_user),
) -> UserResponse:
    """Trả về thông tin tài khoản của người dùng đang đăng nhập từ JWT."""
    return UserResponse.model_validate(current_user)


@router.patch(
    "/me",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="Cập nhật tên hiển thị hồ sơ cá nhân (UC-23)",
    description="Chỉ cho phép cập nhật full_name (BR-19: cố định cả username và email sau khi tạo tài khoản).",
)
def update_current_user_profile(
    data: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    """Cập nhật tên hiển thị (full_name) và trả về thông tin người dùng sau khi lưu."""
    updated_user = update_full_name(db, current_user, data.full_name)
    return UserResponse.model_validate(updated_user)
