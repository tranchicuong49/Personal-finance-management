"""Định nghĩa dữ liệu tạo mới và phản hồi cho Category."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CategoryCreate(BaseModel):
    """Schema nhận dữ liệu tạo danh mục thu/chi từ client."""

    name: str = Field(..., min_length=1, max_length=100)
    type: Literal["income", "expense"]

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Tên danh mục không được để trống")
        if len(cleaned) > 100:
            raise ValueError("Tên danh mục tối đa 100 ký tự")
        return cleaned


class CategoryResponse(BaseModel):
    """Schema phản hồi thông tin danh mục (không chứa user_id)."""

    id: int
    name: str
    type: Literal["income", "expense"]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
