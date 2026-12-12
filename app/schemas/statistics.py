"""Định nghĩa các schema phản hồi cho nhóm chức năng Thống kê tài chính (UC-17 -> UC-21)."""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel


class TotalIncomeResponse(BaseModel):
    """Schema phản hồi tổng thu nhập (UC-17)."""

    total_income: Decimal


class TotalExpenseResponse(BaseModel):
    """Schema phản hồi tổng chi tiêu (UC-18)."""

    total_expense: Decimal


class BalanceResponse(BaseModel):
    """Schema phản hồi tổng thu, tổng chi và số dư (UC-19)."""

    total_income: Decimal
    total_expense: Decimal
    balance: Decimal


class MonthlyStatisticsResponse(BaseModel):
    """Schema phản hồi thống kê thu, chi và số dư theo tháng (UC-20)."""

    year: int
    month: int
    total_income: Decimal
    total_expense: Decimal
    balance: Decimal


class CategoryStatisticItem(BaseModel):
    """Schema phản hồi số liệu thống kê của một danh mục (UC-21)."""

    category_id: int
    category_name: str
    total_amount: Decimal
    percentage: Decimal


class CategoryStatisticsResponse(BaseModel):
    """Schema phản hồi thống kê thu hoặc chi theo từng danh mục (UC-21)."""

    type: Literal["income", "expense"]
    total: Decimal
    items: list[CategoryStatisticItem]
