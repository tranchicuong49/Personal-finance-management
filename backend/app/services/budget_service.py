"""Xử lý nghiệp vụ quản lý ngân sách chi tiêu hằng tháng (UC-29)."""

import calendar
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.budget import Budget
from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.budget import BudgetAlertStatus, BudgetCreate, BudgetResponse
from app.services.category_service import get_category_by_id

TWO_PLACES = Decimal("0.01")
ZERO_DECIMAL = Decimal("0.00")
EIGHTY_DECIMAL = Decimal("80")
HUNDRED_DECIMAL = Decimal("100")


def _quantize_decimal(value: Decimal | int | None) -> Decimal:
    """Chuẩn hóa giá trị tiền tệ/phần trăm về Decimal có đúng 2 chữ số thập phân."""
    if value is None:
        return ZERO_DECIMAL
    return Decimal(value).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


class BudgetCategoryNotFoundError(Exception):
    """Ngoại lệ phát sinh khi danh mục không tồn tại hoặc không thuộc về user (BR-01)."""


class BudgetCategoryTypeError(Exception):
    """Ngoại lệ phát sinh khi đặt ngân sách cho danh mục không phải loại chi tiêu (BR-28)."""


class BudgetAlreadyExistsError(Exception):
    """Ngoại lệ phát sinh khi danh mục đã có ngân sách trong cùng tháng/năm (BR-29)."""


def _resolve_budget_alert_status(
    spent_amount: Decimal,
    limit_amount: Decimal,
) -> BudgetAlertStatus:
    """Phân loại 3 ngưỡng cảnh báo chính xác không bị sai số làm tròn (BR-30)."""
    if spent_amount >= limit_amount:
        return "exceeded"
    if spent_amount * HUNDRED_DECIMAL >= limit_amount * EIGHTY_DECIMAL:
        return "warning"
    return "safe"


def _build_budget_response(
    budget: Budget,
    *,
    category_name: str,
    spent_amount: Decimal,
) -> BudgetResponse:
    """Tổng hợp thông tin ngân sách, số đã chi, số còn lại, % sử dụng và trạng thái cảnh báo."""
    limit_val = _quantize_decimal(budget.limit_amount)
    spent_val = _quantize_decimal(spent_amount)
    remaining_val = _quantize_decimal(limit_val - spent_val)
    usage_pct = (spent_val * HUNDRED_DECIMAL / limit_val).quantize(
        TWO_PLACES,
        rounding=ROUND_HALF_UP,
    )
    alert_status = _resolve_budget_alert_status(spent_val, limit_val)

    return BudgetResponse(
        id=budget.id,
        category_id=budget.category_id,
        category_name=category_name,
        year=budget.year,
        month=budget.month,
        limit_amount=limit_val,
        spent_amount=spent_val,
        remaining_amount=remaining_val,
        usage_percentage=usage_pct,
        alert_status=alert_status,
        created_at=budget.created_at,
    )


def _get_category_monthly_spent(
    db: Session,
    user_id: int,
    category_id: int,
    year: int,
    month: int,
) -> Decimal:
    """Tính tổng chi tiêu thực tế của một danh mục trong tháng/năm chỉ định."""
    first_day = date(year, month, 1)
    last_day = date(year, month, calendar.monthrange(year, month)[1])

    stmt = select(func.coalesce(func.sum(Transaction.amount), 0)).where(
        Transaction.user_id == user_id,
        Transaction.category_id == category_id,
        Transaction.type == "expense",
        Transaction.transaction_date >= first_day,
        Transaction.transaction_date <= last_day,
    )
    return _quantize_decimal(db.scalar(stmt))


def create_budget(
    db: Session,
    current_user: User,
    data: BudgetCreate,
) -> BudgetResponse:
    """Thiết lập hạn mức ngân sách chi tiêu tháng cho một danh mục expense (UC-29)."""
    category = get_category_by_id(db, current_user, data.category_id)
    if category is None:
        raise BudgetCategoryNotFoundError("Không tìm thấy danh mục")

    if category.type != "expense":
        raise BudgetCategoryTypeError(
            "Chỉ được thiết lập ngân sách cho danh mục chi tiêu (expense)"
        )

    dup_stmt = select(Budget.id).where(
        Budget.user_id == current_user.id,
        Budget.category_id == category.id,
        Budget.year == data.year,
        Budget.month == data.month,
    )
    if db.scalar(dup_stmt) is not None:
        raise BudgetAlreadyExistsError(
            "Ngân sách cho danh mục này trong tháng đã tồn tại"
        )

    budget = Budget(
        user_id=current_user.id,
        category_id=category.id,
        category_type="expense",
        year=data.year,
        month=data.month,
        limit_amount=data.limit_amount,
    )
    db.add(budget)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        latest_cat = get_category_by_id(db, current_user, data.category_id)
        if latest_cat is None:
            raise BudgetCategoryNotFoundError("Không tìm thấy danh mục") from exc
        if latest_cat.type != "expense":
            raise BudgetCategoryTypeError(
                "Chỉ được thiết lập ngân sách cho danh mục chi tiêu (expense)"
            ) from exc
        raise BudgetAlreadyExistsError(
            "Ngân sách cho danh mục này trong tháng đã tồn tại"
        ) from exc

    db.refresh(budget)
    spent = _get_category_monthly_spent(
        db,
        current_user.id,
        category.id,
        budget.year,
        budget.month,
    )
    return _build_budget_response(
        budget,
        category_name=category.name,
        spent_amount=spent,
    )
