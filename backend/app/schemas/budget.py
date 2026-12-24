"""Định nghĩa dữ liệu tạo mới và phản hồi cho Budget (UC-29)."""

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

BudgetAlertStatus = Literal["safe", "warning", "exceeded"]


class BudgetCreate(BaseModel):
    """Schema nhận dữ liệu thiết lập hạn mức ngân sách chi tiêu tháng (UC-29)."""

    category_id: int = Field(..., gt=0)
    year: int = Field(..., ge=1900, le=2100)
    month: int = Field(..., ge=1, le=12)
    limit_amount: Decimal = Field(
        ...,
        gt=Decimal("0"),
        lt=Decimal("10000000000000"),
        max_digits=15,
        decimal_places=2,
    )


class BudgetResponse(BaseModel):
    """Schema phản hồi ngân sách kèm tiến độ chi tiêu thực tế và mức cảnh báo (không chứa user_id)."""

    id: int
    category_id: int
    category_name: str
    year: int
    month: int
    limit_amount: Decimal
    spent_amount: Decimal
    remaining_amount: Decimal
    usage_percentage: Decimal
    alert_status: BudgetAlertStatus
    created_at: datetime
