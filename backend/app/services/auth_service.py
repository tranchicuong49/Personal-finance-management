"""Xử lý nghiệp vụ xác thực người dùng (Register, Login, Refresh, Logout, Change Password)."""

from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import (
    create_access_token,
    generate_refresh_token,
    get_refresh_token_expiry,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.services.category_service import seed_default_categories_for_user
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
    """Tìm một User trong bảng users theo username (không phân biệt hoa/thường)."""
    normalized = username.strip().lower()
    stmt = select(User).where(func.lower(User.username) == normalized)
    return db.scalar(stmt)


def get_user_by_email(db: Session, email: str) -> User | None:
    """Tìm một User trong bảng users theo email chuẩn hóa chữ thường (1 email = 1 tài khoản)."""
    normalized = email.strip().lower()
    stmt = select(User).where(func.lower(User.email) == normalized)
    return db.scalar(stmt)


def register_user(db: Session, user_in: UserCreate) -> UserResponse:
    """Xử lý nghiệp vụ đăng ký tài khoản mới, đảm bảo 1 email duy nhất 1 tài khoản (UC-01, BR-03)."""
    normalized_email = str(user_in.email).strip().lower()

    if get_user_by_username(db, user_in.username) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username đã tồn tại",
        )

    if get_user_by_email(db, normalized_email) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email đã được sử dụng cho một tài khoản khác",
        )

    display_name = user_in.full_name if user_in.full_name else user_in.username
    user = User(
        username=user_in.username,
        email=normalized_email,
        full_name=display_name,
        password_hash=hash_password(user_in.password),
    )
    db.add(user)
    try:
        db.flush()
        seed_default_categories_for_user(db, user.id, commit=False)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username hoặc Email đã tồn tại",
        ) from exc

    db.refresh(user)
    return UserResponse.model_validate(user)


def get_user_by_username_or_email(db: Session, identifier: str) -> User | None:
    """Tìm một User theo username hoặc email (không phân biệt hoa/thường)."""
    normalized = identifier.strip().lower()
    stmt = select(User).where(
        or_(
            func.lower(User.username) == normalized,
            func.lower(User.email) == normalized,
        )
    )
    return db.scalar(stmt)


def _issue_refresh_token(db: Session, user_id: int) -> str:
    """Sinh refresh token ngẫu nhiên và lưu bản băm vào database."""
    raw_token = generate_refresh_token()
    refresh_record = RefreshToken(
        user_id=user_id,
        token_hash=hash_refresh_token(raw_token),
        expires_at=get_refresh_token_expiry(),
    )
    db.add(refresh_record)
    return raw_token


def login_user(db: Session, credentials: UserLogin) -> tuple[TokenResponse, str]:
    """Xử lý nghiệp vụ đăng nhập, cấp Access Token và Refresh Token (UC-02)."""
    auth_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Thông tin đăng nhập không chính xác",
        headers={"WWW-Authenticate": "Bearer"},
    )

    user = get_user_by_username_or_email(db, credentials.username_or_email)
    if user is None or not verify_password(credentials.password, user.password_hash):
        raise auth_error

    access_token = create_access_token(subject=user.id)
    raw_refresh_token = _issue_refresh_token(db, user.id)
    db.commit()
    return TokenResponse(access_token=access_token, token_type="bearer"), raw_refresh_token


def refresh_user_token(
    db: Session,
    raw_refresh_token: str | None,
) -> tuple[TokenResponse, str]:
    """Kiểm tra và xoay vòng (rotate) Refresh Token để cấp cặp token mới."""
    refresh_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Refresh token không hợp lệ hoặc đã hết hạn",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if not raw_refresh_token:
        raise refresh_error

    token_hash = hash_refresh_token(raw_refresh_token)
    stmt = select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    stored_token = db.scalar(stmt)
    if stored_token is None or stored_token.revoked_at is not None:
        raise refresh_error

    now = datetime.now(timezone.utc)
    expires_at = stored_token.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= now:
        raise refresh_error

    user = get_user_by_id(db, stored_token.user_id)
    if user is None:
        raise refresh_error

    stored_token.revoked_at = now
    db.add(stored_token)

    new_raw_refresh_token = _issue_refresh_token(db, user.id)
    new_access_token = create_access_token(subject=user.id)
    db.commit()

    return (
        TokenResponse(access_token=new_access_token, token_type="bearer"),
        new_raw_refresh_token,
    )


def logout_user(db: Session, raw_refresh_token: str | None) -> None:
    """Thu hồi refresh token hiện tại trong database khi người dùng đăng xuất (UC-03)."""
    if not raw_refresh_token:
        return

    token_hash = hash_refresh_token(raw_refresh_token)
    stmt = select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    stored_token = db.scalar(stmt)
    if stored_token is not None and stored_token.revoked_at is None:
        stored_token.revoked_at = datetime.now(timezone.utc)
        db.add(stored_token)
        db.commit()


def change_password(
    db: Session,
    current_user: User,
    data: UserChangePassword,
) -> MessageResponse:
    """Xử lý nghiệp vụ đổi mật khẩu và thu hồi các refresh token cũ (UC-05)."""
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

    if hasattr(db, "execute") and getattr(current_user, "id", None) is not None:
        revoke_stmt = (
            update(RefreshToken)
            .where(
                RefreshToken.user_id == current_user.id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=datetime.now(timezone.utc))
        )
        db.execute(revoke_stmt)

    db.commit()
    db.refresh(current_user)
    return MessageResponse(message="Đổi mật khẩu thành công")
