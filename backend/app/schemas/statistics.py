"""Định nghĩa các schema phản hồi cho nhóm chức năng Thống kê tài chính (UC-17 -> UC-21, UC-38)."""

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


class CashflowTrendPoint(BaseModel):
    """Schema một điểm dữ liệu chuỗi thời gian thu - chi - số dư (UC-38)."""

    period: str
    total_income: Decimal
    total_expense: Decimal
    balance: Decimal


class PeriodComparison(BaseModel):
    """Schema đối chiếu biến động thu - chi - số dư so với kỳ liền trước (UC-38)."""

    current_period: str
    previous_period: str
    current_income: Decimal
    previous_income: Decimal
    income_change_amount: Decimal
    income_change_percentage: Decimal | None
    current_expense: Decimal
    previous_expense: Decimal
    expense_change_amount: Decimal
    expense_change_percentage: Decimal | None
    current_balance: Decimal
    previous_balance: Decimal
    balance_change_amount: Decimal
    balance_change_percentage: Decimal | None


class CashflowTrendResponse(BaseModel):
    """Schema phản hồi xu hướng dòng tiền theo ngày/tháng và so sánh kỳ trước (UC-38)."""

    granularity: Literal["daily", "monthly"]
    year: int
    month: int | None
    total_income: Decimal
    total_expense: Decimal
    balance: Decimal
    comparison: PeriodComparison
    items: list[CashflowTrendPoint]
