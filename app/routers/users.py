"""API quản lý thông tin người dùng hiện tại."""

from fastapi import APIRouter, Depends, status

from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.user import UserResponse

router = APIRouter(prefix="/users", tags=["Users"])


@router.get(
    "/me",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="Lấy thông tin người dùng hiện tại (UC-04)",
)
def read_current_user(
    current_user: User = Depends(get_current_user),
) -> UserResponse:
    """Trả về thông tin tài khoản của người dùng đang đăng nhập từ JWT."""
    return UserResponse.model_validate(current_user)
