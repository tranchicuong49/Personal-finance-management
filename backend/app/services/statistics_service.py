"""Xử lý nghiệp vụ thống kê tài chính cá nhân (UC-17 -> UC-21, UC-38)."""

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
    CashflowTrendPoint,
    CashflowTrendResponse,
    CategoryStatisticItem,
    CategoryStatisticsResponse,
    MonthlyStatisticsResponse,
    PeriodComparison,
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


def _calculate_change_percentage(
    current_val: Decimal,
    previous_val: Decimal,
) -> Decimal | None:
    """Tính tỷ lệ % tăng/giảm an toàn (BR-17: không chia cho 0, dùng abs(previous) cho số dư âm)."""
    if previous_val == ZERO_DECIMAL:
        if current_val == ZERO_DECIMAL:
            return ZERO_DECIMAL
        return None
    diff = current_val - previous_val
    return (diff * HUNDRED_DECIMAL / abs(previous_val)).quantize(
        TWO_PLACES,
        rounding=ROUND_HALF_UP,
    )


def _fetch_grouped_daily_amounts(
    db: Session,
    current_user: User,
    date_from: date,
    date_to: date,
) -> list[tuple[date, str, Decimal]]:
    """Truy vấn gộp tổng tiền theo (transaction_date, type) trong 1 câu SQL duy nhất."""
    stmt = (
        select(
            Transaction.transaction_date,
            Transaction.type,
            func.coalesce(func.sum(Transaction.amount), 0),
        )
        .where(
            Transaction.user_id == current_user.id,
            Transaction.transaction_date >= date_from,
            Transaction.transaction_date <= date_to,
        )
        .group_by(Transaction.transaction_date, Transaction.type)
    )
    return [
        (tx_date, tx_type, _quantize_decimal(total_amt))
        for tx_date, tx_type, total_amt in db.execute(stmt).all()
    ]


def _build_period_comparison(
    *,
    current_label: str,
    previous_label: str,
    current_income: Decimal,
    current_expense: Decimal,
    previous_income: Decimal,
    previous_expense: Decimal,
) -> PeriodComparison:
    """Tạo đối tượng PeriodComparison chuẩn hóa chênh lệch tuyệt đối và phần trăm."""
    current_balance = _quantize_decimal(current_income - current_expense)
    previous_balance = _quantize_decimal(previous_income - previous_expense)

    return PeriodComparison(
        current_period=current_label,
        previous_period=previous_label,
        current_income=current_income,
        previous_income=previous_income,
        income_change_amount=_quantize_decimal(current_income - previous_income),
        income_change_percentage=_calculate_change_percentage(
            current_income, previous_income
        ),
        current_expense=current_expense,
        previous_expense=previous_expense,
        expense_change_amount=_quantize_decimal(current_expense - previous_expense),
        expense_change_percentage=_calculate_change_percentage(
            current_expense, previous_expense
        ),
        current_balance=current_balance,
        previous_balance=previous_balance,
        balance_change_amount=_quantize_decimal(current_balance - previous_balance),
        balance_change_percentage=_calculate_change_percentage(
            current_balance, previous_balance
        ),
    )


def get_cashflow_trend(
    db: Session,
    current_user: User,
    *,
    granularity: Literal["daily", "monthly"],
    year: int,
    month: int | None = None,
) -> CashflowTrendResponse:
    """Thống kê chuỗi thời gian thu - chi và so sánh % biến động với kỳ liền trước (UC-38)."""
    if granularity == "daily":
        if month is None:
            raise ValueError("Tham số month là bắt buộc khi granularity='daily'")

        days_in_month = calendar.monthrange(year, month)[1]
        cur_start = date(year, month, 1)
        cur_end = date(year, month, days_in_month)

        if month == 1:
            prev_year, prev_month = year - 1, 12
        else:
            prev_year, prev_month = year, month - 1
        prev_days = calendar.monthrange(prev_year, prev_month)[1]
        prev_start = date(prev_year, prev_month, 1)
        prev_end = date(prev_year, prev_month, prev_days)

        daily_buckets: dict[int, dict[str, Decimal]] = {
            d: {"income": ZERO_DECIMAL, "expense": ZERO_DECIMAL}
            for d in range(1, days_in_month + 1)
        }
        for tx_date, tx_type, amt in _fetch_grouped_daily_amounts(
            db, current_user, cur_start, cur_end
        ):
            daily_buckets[tx_date.day][tx_type] = _quantize_decimal(
                daily_buckets[tx_date.day][tx_type] + amt
            )

        items: list[CashflowTrendPoint] = []
        total_income = ZERO_DECIMAL
        total_expense = ZERO_DECIMAL
        for d in range(1, days_in_month + 1):
            inc = daily_buckets[d]["income"]
            exp = daily_buckets[d]["expense"]
            total_income = _quantize_decimal(total_income + inc)
            total_expense = _quantize_decimal(total_expense + exp)
            items.append(
                CashflowTrendPoint(
                    period=f"{year:04d}-{month:02d}-{d:02d}",
                    total_income=inc,
                    total_expense=exp,
                    balance=_quantize_decimal(inc - exp),
                )
            )

        prev_income = get_total_by_type(
            db, current_user, "income", date_from=prev_start, date_to=prev_end
        )
        prev_expense = get_total_by_type(
            db, current_user, "expense", date_from=prev_start, date_to=prev_end
        )

        comparison = _build_period_comparison(
            current_label=f"{year:04d}-{month:02d}",
            previous_label=f"{prev_year:04d}-{prev_month:02d}",
            current_income=total_income,
            current_expense=total_expense,
            previous_income=prev_income,
            previous_expense=prev_expense,
        )
        return CashflowTrendResponse(
            granularity="daily",
            year=year,
            month=month,
            total_income=total_income,
            total_expense=total_expense,
            balance=_quantize_decimal(total_income - total_expense),
            comparison=comparison,
            items=items,
        )

    # granularity == "monthly": tổng hợp đủ 12 tháng của năm `year` và so sánh với `year - 1`
    cur_start = date(year, 1, 1)
    cur_end = date(year, 12, 31)
    prev_year = year - 1
    prev_start = date(prev_year, 1, 1)
    prev_end = date(prev_year, 12, 31)

    monthly_buckets: dict[int, dict[str, Decimal]] = {
        m: {"income": ZERO_DECIMAL, "expense": ZERO_DECIMAL}
        for m in range(1, 13)
    }
    for tx_date, tx_type, amt in _fetch_grouped_daily_amounts(
        db, current_user, cur_start, cur_end
    ):
        monthly_buckets[tx_date.month][tx_type] = _quantize_decimal(
            monthly_buckets[tx_date.month][tx_type] + amt
        )

    items = []
    total_income = ZERO_DECIMAL
    total_expense = ZERO_DECIMAL
    for m in range(1, 13):
        inc = monthly_buckets[m]["income"]
        exp = monthly_buckets[m]["expense"]
        total_income = _quantize_decimal(total_income + inc)
        total_expense = _quantize_decimal(total_expense + exp)
        items.append(
            CashflowTrendPoint(
                period=f"{year:04d}-{m:02d}",
                total_income=inc,
                total_expense=exp,
                balance=_quantize_decimal(inc - exp),
            )
        )

    prev_income = get_total_by_type(
        db, current_user, "income", date_from=prev_start, date_to=prev_end
    )
    prev_expense = get_total_by_type(
        db, current_user, "expense", date_from=prev_start, date_to=prev_end
    )

    comparison = _build_period_comparison(
        current_label=f"{year:04d}",
        previous_label=f"{prev_year:04d}",
        current_income=total_income,
        current_expense=total_expense,
        previous_income=prev_income,
        previous_expense=prev_expense,
    )
    return CashflowTrendResponse(
        granularity="monthly",
        year=year,
        month=None,
        total_income=total_income,
        total_expense=total_expense,
        balance=_quantize_decimal(total_income - total_expense),
        comparison=comparison,
        items=items,
    )
