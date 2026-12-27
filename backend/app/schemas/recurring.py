"""Định nghĩa dữ liệu tạo mới và phản hồi cho RecurringTransaction (UC-33, UC-34)."""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

RecurringFrequency = Literal["daily", "weekly", "monthly", "yearly"]


def _normalize_description(value: str | None) -> str | None:
    """Chuẩn hóa mô tả mẫu định kỳ: cắt khoảng trắng, chuỗi rỗng chuyển thành None."""
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned if cleaned else None


class RecurringCreate(BaseModel):
    """Schema nhận dữ liệu thiết lập mẫu giao dịch định kỳ mới từ client (UC-33)."""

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
    frequency: RecurringFrequency
    start_date: date
    end_date: date | None = None

    @field_validator("description")
    @classmethod
    def normalize_description(cls, value: str | None) -> str | None:
        return _normalize_description(value)


class RecurringResponse(BaseModel):
    """Schema phản hồi thông tin mẫu giao dịch định kỳ (không chứa user_id)."""

    id: int
    category_id: int
    wallet_id: int | None
    amount: Decimal
    type: Literal["income", "expense"]
    description: str | None
    frequency: RecurringFrequency
    start_date: date
    end_date: date | None
    next_run_date: date
    last_run_date: date | None
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class RecurringListResponse(BaseModel):
    """Schema phản hồi danh sách mẫu giao dịch định kỳ kèm bộ đếm trạng thái (UC-34)."""

    total: int
    active_count: int
    due_count: int
    items: list[RecurringResponse]
