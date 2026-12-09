"""Định nghĩa dữ liệu đăng ký và phản hồi cho User."""

import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


def _validate_username(value: str) -> str:
    """Kiểm tra và chuẩn hóa username dùng chung cho đăng ký và cập nhật hồ sơ."""
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("Username không được để trống")
    if len(cleaned) < 3:
        raise ValueError("Username phải có ít nhất 3 ký tự")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", cleaned):
        raise ValueError(
            "Username chỉ được chứa chữ cái, chữ số và các ký tự '_', '.', '-'"
        )
    return cleaned


def _validate_strong_password(value: str) -> str:
    """Kiểm tra mật khẩu không chỉ gồm khoảng trắng, có ít nhất 1 chữ cái và 1 chữ số."""
    if not value.strip():
        raise ValueError("Mật khẩu không được chỉ chứa khoảng trắng")
    if not any(ch.isalpha() for ch in value) or not any(ch.isdigit() for ch in value):
        raise ValueError("Mật khẩu phải chứa ít nhất một chữ cái và một chữ số")
    return value


class UserCreate(BaseModel):
    """Schema nhận dữ liệu đăng ký tài khoản từ client."""

    username: str = Field(..., min_length=3, max_length=50)
    email: EmailStr = Field(..., max_length=255)
    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("username")
    @classmethod
    def validate_username(cls, value: str) -> str:
        return _validate_username(value)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return _validate_strong_password(value)


class UserResponse(BaseModel):
    """Schema phản hồi thông tin người dùng (không chứa mật khẩu)."""

    id: int
    username: str
    email: EmailStr
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


UserRegister = UserCreate


class UserLogin(BaseModel):
    """Schema nhận dữ liệu đăng nhập từ client."""

    username_or_email: str = Field(..., min_length=1, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("username_or_email")
    @classmethod
    def validate_username_or_email(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Username hoặc email không được để trống")
        return cleaned


class TokenResponse(BaseModel):
    """Schema phản hồi JWT Access Token sau khi đăng nhập thành công."""

    access_token: str
    token_type: str = "bearer"


class UserChangePassword(BaseModel):
    """Schema nhận dữ liệu đổi mật khẩu từ người dùng đã đăng nhập."""

    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, value: str) -> str:
        return _validate_strong_password(value)


class MessageResponse(BaseModel):
    """Schema phản hồi thông báo chung."""

    message: str


class UserUpdate(BaseModel):
    """Schema nhận dữ liệu cập nhật hồ sơ cá nhân (chỉ cho phép đổi username)."""

    username: str = Field(..., min_length=3, max_length=50)

    model_config = ConfigDict(extra="forbid")

    @field_validator("username")
    @classmethod
    def validate_username(cls, value: str) -> str:
        return _validate_username(value)
