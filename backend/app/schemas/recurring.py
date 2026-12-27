"""Định nghĩa dữ liệu tạo mới, cập nhật và phản hồi cho RecurringTransaction (UC-33 -> UC-36)."""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.transaction import TransactionResponse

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


class RecurringUpdate(BaseModel):
    """Schema nhận dữ liệu cập nhật hoặc bật/tắt mẫu giao dịch định kỳ (UC-35)."""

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
    frequency: RecurringFrequency | None = None
    next_run_date: date | None = None
    end_date: date | None = None
    is_active: bool | None = None

    model_config = ConfigDict(extra="forbid")

    @field_validator("description")
    @classmethod
    def normalize_description(cls, value: str | None) -> str | None:
        return _normalize_description(value)

    @model_validator(mode="after")
    def validate_fields(self) -> "RecurringUpdate":
        if not self.model_fields_set:
            raise ValueError("Phải gửi ít nhất một trường để cập nhật")
        for required_if_set in (
            "category_id",
            "amount",
            "type",
            "frequency",
            "next_run_date",
            "is_active",
        ):
            if (
                required_if_set in self.model_fields_set
                and getattr(self, required_if_set) is None
            ):
                raise ValueError(f"Trường '{required_if_set}' không được là null")
        return self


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


class RecurringProcessResponse(BaseModel):
    """Schema phản hồi kết quả quét và sinh giao dịch từ các mẫu định kỳ đến hạn (UC-36)."""

    processed_date: date
    processed_rules_count: int
    generated_transactions_count: int
    deactivated_rules_count: int
    transactions: list[TransactionResponse]
