"""Định nghĩa dữ liệu tạo mới và phản hồi cho Sổ nợ - Debt (UC-39, UC-40, UC-41)."""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator

DebtType = Literal["lend", "borrow"]
DebtStatus = Literal["ongoing", "settled"]


def _validate_person_name(value: str) -> str:
    """Chuẩn hóa và kiểm tra tên đối tác vay/cho vay (1–100 ký tự sau khi cắt khoảng trắng)."""
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("Tên người vay/chủ nợ không được để trống")
    if len(cleaned) > 100:
        raise ValueError("Tên người vay/chủ nợ tối đa 100 ký tự")
    return cleaned


def _normalize_optional_text(value: str | None) -> str | None:
    """Chuẩn hóa văn bản tùy chọn: cắt khoảng trắng, chuỗi rỗng chuyển thành None."""
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned if cleaned else None


class DebtCreate(BaseModel):
    """Schema nhận dữ liệu tạo khoản Đi vay (borrow) hoặc Cho vay (lend) mới (UC-39)."""

    person_name: str = Field(..., min_length=1, max_length=100)
    type: DebtType
    principal_amount: Decimal = Field(
        ...,
        gt=Decimal("0"),
        lt=Decimal("10000000000000"),
        max_digits=15,
        decimal_places=2,
    )
    wallet_id: int | None = Field(default=None, gt=0)
    start_date: date
    due_date: date | None = None
    description: str | None = None

    @field_validator("person_name")
    @classmethod
    def validate_person_name(cls, value: str) -> str:
        return _validate_person_name(value)

    @field_validator("description")
    @classmethod
    def normalize_description(cls, value: str | None) -> str | None:
        return _normalize_optional_text(value)


class DebtResponse(BaseModel):
    """Schema phản hồi thông tin khoản nợ kèm tiến độ trả nợ và cờ quá hạn (không chứa user_id)."""

    id: int
    wallet_id: int | None
    person_name: str
    type: DebtType
    principal_amount: Decimal
    paid_amount: Decimal
    remaining_amount: Decimal
    progress_percentage: Decimal
    start_date: date
    due_date: date | None
    description: str | None
    status: DebtStatus
    is_overdue: bool
    created_at: datetime


class DebtPaymentResponse(BaseModel):
    """Schema phản hồi thông tin một đợt thanh toán nợ trong lịch sử trả góp (không chứa user_id)."""

    id: int
    debt_id: int
    wallet_id: int | None
    amount: Decimal
    payment_date: date
    note: str | None
    created_at: datetime


class DebtDetailResponse(DebtResponse):
    """Schema phản hồi chi tiết một khoản nợ kèm lịch sử từng đợt thanh toán (UC-41)."""

    payments: list[DebtPaymentResponse]


class DebtListResponse(BaseModel):
    """Schema phản hồi danh sách Sổ nợ kèm tổng hợp Phải thu, Phải trả và Công nợ ròng (UC-40)."""

    total: int
    ongoing_count: int
    settled_count: int
    overdue_count: int
    total_receivable: Decimal
    total_payable: Decimal
    net_debt_position: Decimal
    items: list[DebtResponse]
