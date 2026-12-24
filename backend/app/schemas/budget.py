"""Định nghĩa dữ liệu tạo mới, cập nhật và phản hồi cho Budget (UC-29 -> UC-31)."""

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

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


class BudgetUpdate(BaseModel):
    """Schema nhận dữ liệu điều chỉnh hạn mức tiền của ngân sách đã tạo (UC-31)."""

    limit_amount: Decimal = Field(
        ...,
        gt=Decimal("0"),
        lt=Decimal("10000000000000"),
        max_digits=15,
        decimal_places=2,
    )

    model_config = ConfigDict(extra="forbid")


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


class MonthlyBudgetListResponse(BaseModel):
    """Schema phản hồi danh sách ngân sách tháng kèm tổng quan tiến độ và số lượng cảnh báo (UC-30)."""

    year: int
    month: int
    total_limit: Decimal
    total_spent: Decimal
    total_remaining: Decimal
    overall_usage_percentage: Decimal
    overall_alert_status: BudgetAlertStatus
    exceeded_count: int
    warning_count: int
    items: list[BudgetResponse]
