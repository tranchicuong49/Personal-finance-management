"""API quản lý thông tin người dùng hiện tại."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.user import UserResponse, UserUpdate
from app.services.user_service import UsernameAlreadyExistsError, update_username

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
    summary="Cập nhật hồ sơ cá nhân (UC-23)",
    description="Cập nhật username của người dùng hiện tại (BR-19: không cho phép đổi email).",
)
def update_current_user_profile(
    data: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    """Cập nhật username và trả về thông tin người dùng sau khi lưu."""
    try:
        updated_user = update_username(db, current_user, data.username)
    except UsernameAlreadyExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    return UserResponse.model_validate(updated_user)
