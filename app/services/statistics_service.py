"""Xử lý nghiệp vụ thống kê tài chính cá nhân (UC-17 -> UC-21)."""

import calendar
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.category import Category
from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.statistics import (
    BalanceResponse,
    CategoryStatisticItem,
    CategoryStatisticsResponse,
    MonthlyStatisticsResponse,
    TotalExpenseResponse,
    TotalIncomeResponse,
)

TWO_PLACES = Decimal("0.01")
ZERO_DECIMAL = Decimal("0.00")
HUNDRED_DECIMAL = Decimal("100")


def _quantize_decimal(value: Decimal | int | None) -> Decimal:
    """Chuẩn hóa giá trị tiền tệ/phần trăm về Decimal có đúng 2 chữ số thập phân."""
    if value is None:
        return ZERO_DECIMAL
    return Decimal(value).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def get_total_by_type(
    db: Session,
    current_user: User,
    tx_type: Literal["income", "expense"],
    *,
    date_from: date | None = None,
    date_to: date | None = None,
) -> Decimal:
    """Tính tổng số tiền giao dịch theo loại (income/expense) của user hiện tại."""
    conditions = [
        Transaction.user_id == current_user.id,
        Transaction.type == tx_type,
    ]
    if date_from is not None:
        conditions.append(Transaction.transaction_date >= date_from)
    if date_to is not None:
        conditions.append(Transaction.transaction_date <= date_to)

    stmt = select(func.coalesce(func.sum(Transaction.amount), 0)).where(*conditions)
    raw_total = db.scalar(stmt)
    return _quantize_decimal(raw_total)


def get_total_income(
    db: Session,
    current_user: User,
    *,
    date_from: date | None = None,
    date_to: date | None = None,
) -> TotalIncomeResponse:
    """Thống kê tổng thu nhập của người dùng hiện tại (UC-17)."""
    total = get_total_by_type(
        db,
        current_user,
        "income",
        date_from=date_from,
        date_to=date_to,
    )
    return TotalIncomeResponse(total_income=total)


def get_total_expense(
    db: Session,
    current_user: User,
    *,
    date_from: date | None = None,
    date_to: date | None = None,
) -> TotalExpenseResponse:
    """Thống kê tổng chi tiêu của người dùng hiện tại (UC-18)."""
    total = get_total_by_type(
        db,
        current_user,
        "expense",
        date_from=date_from,
        date_to=date_to,
    )
    return TotalExpenseResponse(total_expense=total)


def get_balance(
    db: Session,
    current_user: User,
    *,
    date_from: date | None = None,
    date_to: date | None = None,
) -> BalanceResponse:
    """Thống kê tổng thu, tổng chi và số dư của người dùng hiện tại (UC-19)."""
    total_income = get_total_by_type(
        db,
        current_user,
        "income",
        date_from=date_from,
        date_to=date_to,
    )
    total_expense = get_total_by_type(
        db,
        current_user,
        "expense",
        date_from=date_from,
        date_to=date_to,
    )
    balance = _quantize_decimal(total_income - total_expense)
    return BalanceResponse(
        total_income=total_income,
        total_expense=total_expense,
        balance=balance,
    )


def get_monthly_statistics(
    db: Session,
    current_user: User,
    *,
    year: int,
    month: int,
) -> MonthlyStatisticsResponse:
    """Thống kê tổng thu, tổng chi và số dư trong một tháng cụ thể (UC-20)."""
    first_day = date(year, month, 1)
    last_day_num = calendar.monthrange(year, month)[1]
    last_day = date(year, month, last_day_num)

    total_income = get_total_by_type(
        db,
        current_user,
        "income",
        date_from=first_day,
        date_to=last_day,
    )
    total_expense = get_total_by_type(
        db,
        current_user,
        "expense",
        date_from=first_day,
        date_to=last_day,
    )
    balance = _quantize_decimal(total_income - total_expense)
    return MonthlyStatisticsResponse(
        year=year,
        month=month,
        total_income=total_income,
        total_expense=total_expense,
        balance=balance,
    )


def get_category_statistics(
    db: Session,
    current_user: User,
    *,
    tx_type: Literal["income", "expense"],
    date_from: date | None = None,
    date_to: date | None = None,
) -> CategoryStatisticsResponse:
    """Thống kê số tiền và tỷ trọng phần trăm theo từng danh mục (UC-21)."""
    conditions = [
        Transaction.user_id == current_user.id,
        Category.user_id == current_user.id,
        Transaction.type == tx_type,
    ]
    if date_from is not None:
        conditions.append(Transaction.transaction_date >= date_from)
    if date_to is not None:
        conditions.append(Transaction.transaction_date <= date_to)

    total_expr = func.sum(Transaction.amount).label("total_amount")
    stmt = (
        select(Category.id, Category.name, total_expr)
        .join(Category, Transaction.category_id == Category.id)
        .where(*conditions)
        .group_by(Category.id, Category.name)
        .order_by(total_expr.desc(), Category.id.asc())
    )
    rows = db.execute(stmt).all()

    parsed_rows = [
        (cat_id, cat_name, _quantize_decimal(cat_total))
        for cat_id, cat_name, cat_total in rows
    ]
    overall_total = _quantize_decimal(
        sum((cat_total for _, _, cat_total in parsed_rows), ZERO_DECIMAL)
    )

    if overall_total <= ZERO_DECIMAL or not parsed_rows:
        return CategoryStatisticsResponse(
            type=tx_type,
            total=ZERO_DECIMAL,
            items=[],
        )

    items = [
        CategoryStatisticItem(
            category_id=cat_id,
            category_name=cat_name,
            total_amount=cat_total,
            percentage=(cat_total * HUNDRED_DECIMAL / overall_total).quantize(
                TWO_PLACES,
                rounding=ROUND_HALF_UP,
            ),
        )
        for cat_id, cat_name, cat_total in parsed_rows
    ]
    return CategoryStatisticsResponse(
        type=tx_type,
        total=overall_total,
        items=items,
    )
