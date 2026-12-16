"""Đọc và quản lý cấu hình tập trung của ứng dụng từ biến môi trường."""

from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Quản lý cấu hình tập trung của ứng dụng PFMS."""

    APP_NAME: str = "Personal Finance Management System (PFMS)"
    APP_VERSION: str = "0.1.0"

    DATABASE_URL: str
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15

    # Refresh token (lưu trong HttpOnly cookie)
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    REFRESH_COOKIE_NAME: str = "refresh_token"
    REFRESH_COOKIE_PATH: str = "/auth"
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"

    # Danh sách địa chỉ frontend được phép gọi API, ngăn cách bằng dấu phẩy
    FRONTEND_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins(self) -> list[str]:
        """Trả về danh sách origin frontend đã tách từ FRONTEND_ORIGINS."""
        return [origin.strip() for origin in self.FRONTEND_ORIGINS.split(",") if origin.strip()]


settings = Settings()
