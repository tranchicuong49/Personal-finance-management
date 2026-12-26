"""Định nghĩa dữ liệu tạo mới, cập nhật và phản hồi cho Transaction."""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def _normalize_description(value: str | None) -> str | None:
    """Chuẩn hóa mô tả giao dịch: cắt khoảng trắng, chuỗi rỗng chuyển thành None."""
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned if cleaned else None


class TransactionCreate(BaseModel):
    """Schema nhận dữ liệu tạo giao dịch thu/chi từ client."""

    category_id: int = Field(..., gt=0)
    wallet_id: int | None = Field(default=None, gt=0)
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
        return _normalize_description(value)


class TransactionUpdate(BaseModel):
    """Schema nhận dữ liệu cập nhật giao dịch thu/chi (tùy chọn từng trường, UC-14)."""

    category_id: int | None = Field(default=None, gt=0)
    wallet_id: int | None = Field(default=None, gt=0)
    amount: Decimal | None = Field(
        default=None,
        gt=Decimal("0"),
        lt=Decimal("10000000000000"),
        max_digits=15,
        decimal_places=2,
    )
    type: Literal["income", "expense"] | None = None
    description: str | None = None
    transaction_date: date | None = None

    model_config = ConfigDict(extra="forbid")

    @field_validator("description")
    @classmethod
    def normalize_description(cls, value: str | None) -> str | None:
        return _normalize_description(value)

    @model_validator(mode="after")
    def validate_fields(self) -> "TransactionUpdate":
        if not self.model_fields_set:
            raise ValueError("Phải gửi ít nhất một trường để cập nhật")
        for required_if_set in ("category_id", "amount", "type", "transaction_date"):
            if required_if_set in self.model_fields_set and getattr(self, required_if_set) is None:
                raise ValueError(f"Trường '{required_if_set}' không được là null")
        return self


class TransactionResponse(BaseModel):
    """Schema phản hồi thông tin giao dịch (không chứa user_id)."""

    id: int
    category_id: int
    wallet_id: int | None = None
    recurring_id: int | None = None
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
