"""Định nghĩa dữ liệu tạo mới, cập nhật và phản hồi cho Category."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def _validate_category_name(value: str) -> str:
    """Chuẩn hóa và kiểm tra tên danh mục (1–100 ký tự sau khi cắt khoảng trắng)."""
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("Tên danh mục không được để trống")
    if len(cleaned) > 100:
        raise ValueError("Tên danh mục tối đa 100 ký tự")
    return cleaned


def _validate_category_icon(value: str) -> str:
    """Chuẩn hóa và kiểm tra mã định danh icon danh mục (1–50 ký tự)."""
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("Mã icon không được để trống")
    if len(cleaned) > 50:
        raise ValueError("Mã icon tối đa 50 ký tự")
    return cleaned


class CategoryCreate(BaseModel):
    """Schema nhận dữ liệu tạo danh mục thu/chi từ client."""

    name: str = Field(..., min_length=1, max_length=100)
    type: Literal["income", "expense"]
    icon: str = Field(default="tag", min_length=1, max_length=50)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _validate_category_name(value)

    @field_validator("icon")
    @classmethod
    def validate_icon(cls, value: str) -> str:
        return _validate_category_icon(value)


class CategoryUpdate(BaseModel):
    """Schema nhận dữ liệu cập nhật danh mục thu/chi (tùy chọn từng trường)."""

    name: str | None = Field(default=None, min_length=1, max_length=100)
    type: Literal["income", "expense"] | None = None
    icon: str | None = Field(default=None, min_length=1, max_length=50)

    model_config = ConfigDict(extra="forbid")

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("Tên danh mục không được là null")
        return _validate_category_name(value)

    @field_validator("icon")
    @classmethod
    def validate_icon(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("Mã icon không được là null")
        return _validate_category_icon(value)

    @model_validator(mode="after")
    def validate_at_least_one_field(self) -> "CategoryUpdate":
        if not self.model_fields_set:
            raise ValueError("Phải gửi ít nhất một trường để cập nhật")
        if "type" in self.model_fields_set and self.type is None:
            raise ValueError("Loại danh mục không được là null")
        if "icon" in self.model_fields_set and self.icon is None:
            raise ValueError("Mã icon không được là null")
        return self


class CategoryResponse(BaseModel):
    """Schema phản hồi thông tin danh mục (không chứa user_id)."""

    id: int
    name: str
    type: Literal["income", "expense"]
    icon: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
