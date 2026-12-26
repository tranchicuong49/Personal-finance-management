"""Xử lý nghiệp vụ quản lý ngân sách chi tiêu hằng tháng (UC-29 -> UC-32)."""

import calendar
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.budget import Budget
from app.models.category import Category
from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.budget import (
    BudgetAlertStatus,
    BudgetCreate,
    BudgetResponse,
    BudgetUpdate,
    MonthlyBudgetListResponse,
)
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


def get_monthly_budgets(
    db: Session,
    current_user: User,
    *,
    year: int,
    month: int,
) -> MonthlyBudgetListResponse:
    """Lấy danh sách ngân sách trong tháng kèm tổng hợp thực chi và thống kê cảnh báo không bị N+1 query (UC-30)."""
    budget_stmt = (
        select(Budget, Category.name)
        .join(
            Category,
            (Category.id == Budget.category_id)
            & (Category.user_id == Budget.user_id),
        )
        .where(
            Budget.user_id == current_user.id,
            Budget.year == year,
            Budget.month == month,
        )
        .order_by(Budget.id.asc())
    )
    budget_rows = db.execute(budget_stmt).all()

    if not budget_rows:
        return MonthlyBudgetListResponse(
            year=year,
            month=month,
            total_limit=ZERO_DECIMAL,
            total_spent=ZERO_DECIMAL,
            total_remaining=ZERO_DECIMAL,
            overall_usage_percentage=ZERO_DECIMAL,
            overall_alert_status="safe",
            exceeded_count=0,
            warning_count=0,
            items=[],
        )

    category_ids = [b.category_id for b, _ in budget_rows]
    first_day = date(year, month, 1)
    last_day = date(year, month, calendar.monthrange(year, month)[1])

    spent_stmt = (
        select(
            Transaction.category_id,
            func.coalesce(func.sum(Transaction.amount), 0),
        )
        .where(
            Transaction.user_id == current_user.id,
            Transaction.type == "expense",
            Transaction.category_id.in_(category_ids),
            Transaction.transaction_date >= first_day,
            Transaction.transaction_date <= last_day,
        )
        .group_by(Transaction.category_id)
    )
    spent_map: dict[int, Decimal] = {
        cat_id: _quantize_decimal(total_amt)
        for cat_id, total_amt in db.execute(spent_stmt).all()
    }

    items: list[BudgetResponse] = []
    total_limit = ZERO_DECIMAL
    total_spent = ZERO_DECIMAL
    exceeded_count = 0
    warning_count = 0

    for budget, category_name in budget_rows:
        cat_spent = spent_map.get(budget.category_id, ZERO_DECIMAL)
        item = _build_budget_response(
            budget,
            category_name=category_name,
            spent_amount=cat_spent,
        )
        items.append(item)
        total_limit = _quantize_decimal(total_limit + item.limit_amount)
        total_spent = _quantize_decimal(total_spent + item.spent_amount)
        if item.alert_status == "exceeded":
            exceeded_count += 1
        elif item.alert_status == "warning":
            warning_count += 1

    # Sắp xếp ưu tiên danh mục có tỷ lệ sử dụng ngân sách cao nhất lên đầu để dễ nhận diện rủi ro
    items.sort(key=lambda item: (-item.usage_percentage, item.id))

    total_remaining = _quantize_decimal(total_limit - total_spent)
    overall_pct = (total_spent * HUNDRED_DECIMAL / total_limit).quantize(
        TWO_PLACES,
        rounding=ROUND_HALF_UP,
    )
    overall_status = _resolve_budget_alert_status(total_spent, total_limit)

    return MonthlyBudgetListResponse(
        year=year,
        month=month,
        total_limit=total_limit,
        total_spent=total_spent,
        total_remaining=total_remaining,
        overall_usage_percentage=overall_pct,
        overall_alert_status=overall_status,
        exceeded_count=exceeded_count,
        warning_count=warning_count,
        items=items,
    )


def get_budget_by_id(
    db: Session,
    current_user: User,
    budget_id: int,
) -> BudgetResponse | None:
    """Xem chi tiết một thiết lập ngân sách kèm tiến độ chi tiêu hiện tại (UC-30)."""
    stmt = (
        select(Budget, Category.name)
        .join(
            Category,
            (Category.id == Budget.category_id)
            & (Category.user_id == Budget.user_id),
        )
        .where(
            Budget.id == budget_id,
            Budget.user_id == current_user.id,
        )
    )
    row = db.execute(stmt).first()
    if row is None:
        return None

    budget, category_name = row
    spent = _get_category_monthly_spent(
        db,
        current_user.id,
        budget.category_id,
        budget.year,
        budget.month,
    )
    return _build_budget_response(
        budget,
        category_name=category_name,
        spent_amount=spent,
    )


def update_budget(
    db: Session,
    current_user: User,
    budget_id: int,
    data: BudgetUpdate,
) -> BudgetResponse | None:
    """Cập nhật số tiền hạn mức của ngân sách và tính lại ngay tiến độ & mức cảnh báo (UC-31)."""
    stmt = (
        select(Budget, Category.name)
        .join(
            Category,
            (Category.id == Budget.category_id)
            & (Category.user_id == Budget.user_id),
        )
        .where(
            Budget.id == budget_id,
            Budget.user_id == current_user.id,
        )
    )
    row = db.execute(stmt).first()
    if row is None:
        return None

    budget, category_name = row
    budget.limit_amount = data.limit_amount
    db.add(budget)
    db.commit()
    db.refresh(budget)

    spent = _get_category_monthly_spent(
        db,
        current_user.id,
        budget.category_id,
        budget.year,
        budget.month,
    )
    return _build_budget_response(
        budget,
        category_name=category_name,
        spent_amount=spent,
    )


def delete_budget(
    db: Session,
    current_user: User,
    budget_id: int,
) -> bool:
    """Xóa vĩnh viễn thiết lập ngân sách thuộc về người dùng hiện tại (UC-32)."""
    stmt = select(Budget).where(
        Budget.id == budget_id,
        Budget.user_id == current_user.id,
    )
    budget = db.scalars(stmt).first()
    if budget is None:
        return False

    db.delete(budget)
    db.commit()
    return True
