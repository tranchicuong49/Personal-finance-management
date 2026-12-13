"""API đăng ký, đăng nhập, làm mới token, đăng xuất và đổi mật khẩu."""

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.core.config import settings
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
from app.services.auth_service import (
    change_password,
    login_user,
    logout_user,
    refresh_user_token,
    register_user,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _set_refresh_cookie(response: Response, raw_refresh_token: str) -> None:
    """Gắn refresh token vào HttpOnly cookie cho trình duyệt."""
    response.set_cookie(
        key=settings.REFRESH_COOKIE_NAME,
        value=raw_refresh_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
        path=settings.REFRESH_COOKIE_PATH,
    )


def _clear_refresh_cookie(response: Response) -> None:
    """Xóa HttpOnly cookie chứa refresh token trên trình duyệt."""
    response.delete_cookie(
        key=settings.REFRESH_COOKIE_NAME,
        path=settings.REFRESH_COOKIE_PATH,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
    )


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
    response: Response,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Xác thực tài khoản, trả về Access Token và đặt Refresh Token vào HttpOnly cookie."""
    token_response, raw_refresh_token = login_user(db, credentials)
    _set_refresh_cookie(response, raw_refresh_token)
    return token_response


@router.post(
    "/refresh",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Làm mới Access Token từ HttpOnly cookie",
)
def refresh_token(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Đọc refresh token từ HttpOnly cookie, xoay vòng token và cấp Access Token mới."""
    raw_refresh_token = request.cookies.get(settings.REFRESH_COOKIE_NAME)
    token_response, new_raw_refresh_token = refresh_user_token(db, raw_refresh_token)
    _set_refresh_cookie(response, new_raw_refresh_token)
    return token_response


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Đăng xuất tài khoản (UC-03)",
)
def logout(
    request: Request,
    db: Session = Depends(get_db),
) -> Response:
    """Thu hồi refresh token trong database và xóa HttpOnly cookie phía trình duyệt."""
    raw_refresh_token = request.cookies.get(settings.REFRESH_COOKIE_NAME)
    logout_user(db, raw_refresh_token)
    resp = Response(status_code=status.HTTP_204_NO_CONTENT)
    _clear_refresh_cookie(resp)
    return resp


@router.post(
    "/change-password",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Đổi mật khẩu tài khoản (UC-05)",
)
def change_user_password(
    data: UserChangePassword,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Đổi mật khẩu cho người dùng hiện tại và xóa phiên refresh token cũ."""
    result = change_password(db, current_user, data)
    _clear_refresh_cookie(response)
    return result
