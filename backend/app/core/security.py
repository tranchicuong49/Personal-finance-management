"""Mã hóa mật khẩu, xử lý JWT Access Token và Refresh Token."""

import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

from app.core.config import settings

password_hash = PasswordHash((Argon2Hasher(),))


def hash_password(password: str) -> str:
    """Băm mật khẩu bằng thuật toán Argon2 trước khi lưu vào database."""
    return password_hash.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Kiểm tra mật khẩu người dùng nhập có khớp với mật khẩu đã băm hay không."""
    return password_hash.verify(plain_password, hashed_password)


def create_access_token(
    subject: str | int,
    expires_delta: timedelta | None = None,
) -> str:
    """Tạo JWT Access Token chứa sub (user id) và exp (thời điểm hết hạn)."""
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    payload: dict[str, Any] = {
        "sub": str(subject),
        "exp": expire,
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    """Giải mã và xác minh JWT Access Token; báo lỗi nếu không hợp lệ hoặc hết hạn."""
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
        )
    except jwt.ExpiredSignatureError as exc:
        raise ValueError("Token đã hết hạn") from exc
    except jwt.InvalidTokenError as exc:
        raise ValueError("Token không hợp lệ") from exc

    if "sub" not in payload:
        raise ValueError("Token thiếu thông tin định danh người dùng")
    return payload


def generate_refresh_token() -> str:
    """Tạo refresh token ngẫu nhiên, đủ mạnh về mặt mật mã."""
    return secrets.token_urlsafe(64)


def hash_refresh_token(token: str) -> str:
    """Băm refresh token bằng SHA-256 để lưu vào database.

    Token là chuỗi ngẫu nhiên dài nên SHA-256 là đủ an toàn và cho phép tra cứu nhanh;
    mật khẩu người dùng thì vẫn phải dùng Argon2.
    """
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def get_refresh_token_expiry() -> datetime:
    """Tính thời điểm hết hạn của refresh token mới."""
    return datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
