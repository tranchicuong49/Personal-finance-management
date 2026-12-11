"""Định nghĩa dữ liệu tạo mới và phản hồi cho Transaction."""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class TransactionCreate(BaseModel):
    """Schema nhận dữ liệu tạo giao dịch thu/chi từ client."""

    category_id: int = Field(..., gt=0)
    amount: Decimal = Field(
        ...,
        gt=Decimal("0"),
        lt=Decimal("10000000000000"),
        max_digits=15,
        decimal_places=2,
    )
    type: Literal["income", "expense"]
    description: str | None = None
    transaction_date: date

    @field_validator("description")
    @classmethod
    def normalize_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned if cleaned else None


class TransactionResponse(BaseModel):
    """Schema phản hồi thông tin giao dịch (không chứa user_id)."""

    id: int
    category_id: int
    amount: Decimal
    type: Literal["income", "expense"]
    description: str | None
    transaction_date: date
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TransactionListResponse(BaseModel):
    """Schema phản hồi danh sách giao dịch có phân trang (UC-12)."""

    items: list[TransactionResponse]
    total: int
    page: int
    page_size: int
