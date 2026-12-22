"""API thống kê tài chính cá nhân của người dùng (UC-17 -> UC-21, UC-38)."""

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.statistics import (
    BalanceResponse,
    CashflowTrendResponse,
    CategoryStatisticsResponse,
    MonthlyStatisticsResponse,
    TotalExpenseResponse,
    TotalIncomeResponse,
)
from app.services.statistics_service import (
    get_balance,
    get_cashflow_trend,
    get_category_statistics,
    get_monthly_statistics,
    get_total_expense,
    get_total_income,
)

router = APIRouter(prefix="/statistics", tags=["Statistics"])


def _validate_date_range(date_from: date | None, date_to: date | None) -> None:
    """Kiểm tra khoảng ngày hợp lệ (date_from <= date_to), dùng chung cho các API thống kê."""
    if date_from is not None and date_to is not None and date_from > date_to:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="date_from không được lớn hơn date_to",
        )


@router.get(
    "/total-income",
    response_model=TotalIncomeResponse,
    status_code=status.HTTP_200_OK,
    summary="Thống kê tổng thu nhập (UC-17)",
)
def read_total_income(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TotalIncomeResponse:
    """Tính tổng thu nhập của người dùng hiện tại theo khoảng thời gian tùy chọn."""
    _validate_date_range(date_from, date_to)
    return get_total_income(db, current_user, date_from=date_from, date_to=date_to)


@router.get(
    "/total-expense",
    response_model=TotalExpenseResponse,
    status_code=status.HTTP_200_OK,
    summary="Thống kê tổng chi tiêu (UC-18)",
)
def read_total_expense(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TotalExpenseResponse:
    """Tính tổng chi tiêu của người dùng hiện tại theo khoảng thời gian tùy chọn."""
    _validate_date_range(date_from, date_to)
    return get_total_expense(db, current_user, date_from=date_from, date_to=date_to)


@router.get(
    "/balance",
    response_model=BalanceResponse,
    status_code=status.HTTP_200_OK,
    summary="Thống kê tổng thu, tổng chi và số dư (UC-19)",
)
def read_balance(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BalanceResponse:
    """Tính tổng thu, tổng chi và số dư của người dùng hiện tại theo khoảng thời gian tùy chọn."""
    _validate_date_range(date_from, date_to)
    return get_balance(db, current_user, date_from=date_from, date_to=date_to)


@router.get(
    "/monthly",
    response_model=MonthlyStatisticsResponse,
    status_code=status.HTTP_200_OK,
    summary="Thống kê thu chi theo tháng (UC-20)",
)
def read_monthly_statistics(
    year: int = Query(..., ge=1900, le=2100),
    month: int = Query(..., ge=1, le=12),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MonthlyStatisticsResponse:
    """Tính tổng thu, tổng chi và số dư trong một tháng cụ thể của năm."""
    return get_monthly_statistics(db, current_user, year=year, month=month)


@router.get(
    "/by-category",
    response_model=CategoryStatisticsResponse,
    status_code=status.HTTP_200_OK,
    summary="Thống kê thu/chi theo từng danh mục (UC-21)",
)
def read_category_statistics(
    type: Literal["income", "expense"] = Query(...),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CategoryStatisticsResponse:
    """Thống kê tổng số tiền và tỷ trọng phần trăm của từng danh mục theo loại thu hoặc chi."""
    _validate_date_range(date_from, date_to)
    return get_category_statistics(
        db,
        current_user,
        tx_type=type,
        date_from=date_from,
        date_to=date_to,
    )


@router.get(
    "/trend",
    response_model=CashflowTrendResponse,
    status_code=status.HTTP_200_OK,
    summary="Thống kê xu hướng dòng tiền và so sánh kỳ trước (UC-38)",
)
def read_cashflow_trend(
    granularity: Literal["daily", "monthly"] = Query(default="daily"),
    year: int = Query(..., ge=1900, le=2100),
    month: int | None = Query(default=None, ge=1, le=12),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CashflowTrendResponse:
    """Thống kê chuỗi thời gian thu - chi theo ngày trong tháng hoặc 12 tháng trong năm kèm so sánh kỳ trước."""
    if granularity == "daily" and month is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cần cung cấp tham số month (1..12) khi granularity='daily'",
        )
    return get_cashflow_trend(
        db,
        current_user,
        granularity=granularity,
        year=year,
        month=month,
    )
