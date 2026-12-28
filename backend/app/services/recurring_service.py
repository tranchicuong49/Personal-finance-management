"""Xử lý nghiệp vụ quản lý các mẫu giao dịch định kỳ tự động (UC-33 -> UC-36)."""

import calendar
from datetime import date, timedelta
from typing import Any, Literal

from sqlalchemy import and_, not_, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.recurring_transaction import RecurringTransaction
from app.models.transaction import Transaction
from app.models.user import User
from app.models.wallet import Wallet
from app.schemas.recurring import (
    RecurringCreate,
    RecurringFrequency,
    RecurringListResponse,
    RecurringProcessResponse,
    RecurringResponse,
    RecurringUpdate,
)
from app.schemas.transaction import TransactionResponse
from app.services.category_service import get_category_by_id
from app.services.wallet_service import (
    assert_wallets_non_negative_after_flush,
    capture_wallet_balances,
)

MAX_CATCHUP_OCCURRENCES_PER_RULE = 366


class RecurringInvalidDateRangeError(Exception):
    """Ngoại lệ phát sinh khi end_date nhỏ hơn start_date (BR-31)."""


class RecurringCategoryNotFoundError(Exception):
    """Ngoại lệ phát sinh khi danh mục không tồn tại hoặc không thuộc về user (BR-01, BR-11)."""


class RecurringCategoryTypeMismatchError(Exception):
    """Ngoại lệ phát sinh khi loại mẫu định kỳ không khớp với loại danh mục (BR-11)."""


class RecurringWalletNotFoundError(Exception):
    """Ngoại lệ phát sinh khi ví không tồn tại hoặc không thuộc về user (BR-01, BR-11)."""


class RecurringRuleExpiredError(Exception):
    """Ngoại lệ phát sinh khi kích hoạt lại mẫu định kỳ đã vượt quá ngày kết thúc end_date (BR-31)."""


def advance_date_by_frequency(
    current_date: date,
    frequency: str,
    *,
    anchor_day: int | None = None,
) -> date:
    """Tịnh tiến ngày chạy kế tiếp theo đúng lịch dương (giữ mốc ngày cuối tháng / năm nhuận)."""
    if frequency == "daily":
        return current_date + timedelta(days=1)
    if frequency == "weekly":
        return current_date + timedelta(days=7)
    if frequency == "monthly":
        if current_date.month == 12:
            next_year, next_month = current_date.year + 1, 1
        else:
            next_year, next_month = current_date.year, current_date.month + 1
        target_day = anchor_day if anchor_day is not None else current_date.day
        clamped_day = min(target_day, calendar.monthrange(next_year, next_month)[1])
        return date(next_year, next_month, clamped_day)
    if frequency == "yearly":
        next_year = current_date.year + 1
        target_month = current_date.month
        target_day = anchor_day if anchor_day is not None else current_date.day
        clamped_day = min(target_day, calendar.monthrange(next_year, target_month)[1])
        return date(next_year, target_month, clamped_day)
    raise ValueError(f"Chu kỳ không hợp lệ: {frequency}")


def _fmt_vn_date(value: date) -> str:
    """Định dạng ngày sang chuỗi dd/mm/yyyy thân thiện cho thông báo tiếng Việt."""
    return value.strftime("%d/%m/%Y")


def _fast_forward_next_run_date_for_reactivation(
    next_run_date: date,
    *,
    start_date: date,
    end_date: date | None,
    frequency: str,
    reference_today: date | None = None,
) -> date:
    """Đẩy next_run_date từ quá khứ lên kỳ >= hôm nay khi bật lại lịch đã tạm dừng để không trừ bù kỳ nghỉ."""
    today = reference_today or date.today()
    candidate = next_run_date
    anchor_day = start_date.day
    while candidate < today:
        candidate = advance_date_by_frequency(
            candidate,
            frequency,
            anchor_day=anchor_day,
        )
    if end_date is not None and candidate > end_date:
        raise RecurringRuleExpiredError(
            f"Lịch định kỳ đã quá ngày kết thúc ({_fmt_vn_date(end_date)}); hãy gia hạn ngày kết thúc trước khi bật lại."
        )
    return candidate


def _verify_user_wallet(
    db: Session,
    current_user: User,
    wallet_id: int | None,
) -> None:
    """Kiểm tra ví tồn tại và thuộc quyền sở hữu của user hiện tại."""
    if wallet_id is None:
        return
    stmt = select(Wallet.id).where(
        Wallet.id == wallet_id,
        Wallet.user_id == current_user.id,
    )
    if db.scalar(stmt) is None:
        raise RecurringWalletNotFoundError("Không tìm thấy ví")


def create_recurring_rule(
    db: Session,
    current_user: User,
    data: RecurringCreate,
) -> RecurringTransaction:
    """Tạo mới một mẫu giao dịch định kỳ tự động cho người dùng hiện tại (UC-33)."""
    if data.end_date is not None and data.end_date < data.start_date:
        raise RecurringInvalidDateRangeError(
            f"Ngày kết thúc không được nhỏ hơn ngày bắt đầu ({_fmt_vn_date(data.start_date)})."
        )

    category = get_category_by_id(db, current_user, data.category_id)
    if category is None:
        raise RecurringCategoryNotFoundError("Không tìm thấy danh mục")

    if category.type != data.type:
        raise RecurringCategoryTypeMismatchError(
            "Loại giao dịch định kỳ không khớp với loại danh mục"
        )

    _verify_user_wallet(db, current_user, data.wallet_id)

    rule = RecurringTransaction(
        user_id=current_user.id,
        category_id=category.id,
        wallet_id=data.wallet_id,
        amount=data.amount,
        type=data.type,
        description=data.description,
        frequency=data.frequency,
        start_date=data.start_date,
        end_date=data.end_date,
        next_run_date=data.start_date,
        last_run_date=None,
        is_active=True,
    )
    db.add(rule)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if data.wallet_id is not None:
            _verify_user_wallet(db, current_user, data.wallet_id)
        latest_cat = get_category_by_id(db, current_user, data.category_id)
        if latest_cat is not None and latest_cat.type != data.type:
            raise RecurringCategoryTypeMismatchError(
                "Loại giao dịch định kỳ không khớp với loại danh mục"
            ) from exc
        raise RecurringCategoryNotFoundError("Không tìm thấy danh mục") from exc

    db.refresh(rule)
    return rule


def get_recurring_rules(
    db: Session,
    current_user: User,
    *,
    is_active: bool | None = None,
    lifecycle_status: Literal["active", "expired", "paused"] | None = None,
    tx_type: Literal["income", "expense"] | None = None,
    frequency: RecurringFrequency | None = None,
    due_only: bool = False,
) -> RecurringListResponse:
    """Lấy danh sách mẫu giao dịch định kỳ của user, hỗ trợ phân tách rõ Đang bật / Đến hạn cuối / Tạm dừng (UC-34)."""
    today = date.today()
    conditions: list[Any] = [RecurringTransaction.user_id == current_user.id]

    expired_condition = and_(
        RecurringTransaction.is_active.is_(False),
        RecurringTransaction.end_date.is_not(None),
        or_(
            RecurringTransaction.next_run_date > RecurringTransaction.end_date,
            RecurringTransaction.end_date < today,
        ),
    )

    if lifecycle_status == "active":
        conditions.append(RecurringTransaction.is_active.is_(True))
    elif lifecycle_status == "expired":
        conditions.append(expired_condition)
    elif lifecycle_status == "paused":
        conditions.append(
            and_(
                RecurringTransaction.is_active.is_(False),
                not_(expired_condition),
            )
        )
    elif is_active is not None:
        conditions.append(RecurringTransaction.is_active == is_active)

    if tx_type is not None:
        conditions.append(RecurringTransaction.type == tx_type)
    if frequency is not None:
        conditions.append(RecurringTransaction.frequency == frequency)
    if due_only:
        conditions.append(RecurringTransaction.is_active.is_(True))
        conditions.append(RecurringTransaction.next_run_date <= today)

    stmt = (
        select(RecurringTransaction)
        .where(*conditions)
        .order_by(
            RecurringTransaction.is_active.desc(),
            RecurringTransaction.next_run_date.asc(),
            RecurringTransaction.id.asc(),
        )
    )
    rules = list(db.scalars(stmt).all())

    active_count = sum(1 for r in rules if r.is_active)
    due_count = sum(1 for r in rules if r.is_active and r.next_run_date <= today)

    return RecurringListResponse(
        total=len(rules),
        active_count=active_count,
        due_count=due_count,
        items=[RecurringResponse.model_validate(r) for r in rules],
    )


def get_recurring_rule_by_id(
    db: Session,
    current_user: User,
    recurring_id: int,
) -> RecurringTransaction | None:
    """Tìm một mẫu giao dịch định kỳ theo ID thuộc về chính người dùng hiện tại (UC-34)."""
    stmt = select(RecurringTransaction).where(
        RecurringTransaction.id == recurring_id,
        RecurringTransaction.user_id == current_user.id,
    )
    return db.scalars(stmt).first()


def update_recurring_rule(
    db: Session,
    current_user: User,
    recurring_id: int,
    data: RecurringUpdate,
) -> RecurringTransaction | None:
    """Cập nhật thông số hoặc bật/tắt trạng thái của mẫu giao dịch định kỳ (UC-35)."""
    rule = get_recurring_rule_by_id(db, current_user, recurring_id)
    if rule is None:
        return None

    updates = data.model_dump(exclude_unset=True)
    new_category_id = updates.get("category_id", rule.category_id)
    new_type = updates.get("type", rule.type)
    new_frequency = updates.get("frequency", rule.frequency)
    new_end_date = updates.get("end_date", rule.end_date)

    if new_end_date is not None and new_end_date < rule.start_date:
        raise RecurringInvalidDateRangeError(
            f"Ngày kết thúc không được nhỏ hơn ngày bắt đầu ({_fmt_vn_date(rule.start_date)})."
        )

    if "next_run_date" in updates:
        explicit_next = updates["next_run_date"]
        if explicit_next < rule.start_date:
            raise RecurringInvalidDateRangeError(
                f"Ngày chạy kế tiếp không được nhỏ hơn ngày bắt đầu ({_fmt_vn_date(rule.start_date)})."
            )
        if new_end_date is not None and explicit_next > new_end_date:
            raise RecurringInvalidDateRangeError(
                f"Ngày chạy kế tiếp không được lớn hơn ngày kết thúc ({_fmt_vn_date(new_end_date)})."
            )

    if "category_id" in updates or "type" in updates:
        category = get_category_by_id(db, current_user, new_category_id)
        if category is None:
            raise RecurringCategoryNotFoundError("Không tìm thấy danh mục")
        if category.type != new_type:
            raise RecurringCategoryTypeMismatchError(
                "Loại giao dịch định kỳ không khớp với loại danh mục"
            )

    if "wallet_id" in updates:
        _verify_user_wallet(db, current_user, updates["wallet_id"])

    was_inactive = not rule.is_active
    activating_now = was_inactive and updates.get("is_active") is True
    if activating_now and "next_run_date" not in updates:
        updates["next_run_date"] = _fast_forward_next_run_date_for_reactivation(
            rule.next_run_date,
            start_date=rule.start_date,
            end_date=new_end_date,
            frequency=new_frequency,
        )
    elif (
        rule.is_active
        and updates.get("is_active", True)
        and "end_date" in updates
        and new_end_date is not None
        and updates.get("next_run_date", rule.next_run_date) > new_end_date
    ):
        # Nếu hạ end_date xuống trước next_run_date hiện tại của lịch đang chạy, tự động ngắt kích hoạt
        updates["is_active"] = False

    for field_name, value in updates.items():
        setattr(rule, field_name, value)

    db.add(rule)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if "wallet_id" in updates and updates["wallet_id"] is not None:
            _verify_user_wallet(db, current_user, updates["wallet_id"])
        latest_cat = get_category_by_id(db, current_user, new_category_id)
        if latest_cat is not None and latest_cat.type != new_type:
            raise RecurringCategoryTypeMismatchError(
                "Loại giao dịch định kỳ không khớp với loại danh mục"
            ) from exc
        raise RecurringCategoryNotFoundError("Không tìm thấy danh mục") from exc

    db.refresh(rule)
    return rule


def toggle_recurring_rule(
    db: Session,
    current_user: User,
    recurring_id: int,
) -> RecurringTransaction | None:
    """Đảo trạng thái Bật <-> Tắt (is_active) của mẫu định kỳ, tự động trượt ngày nếu bật lại từ quá khứ (UC-35)."""
    rule = get_recurring_rule_by_id(db, current_user, recurring_id)
    if rule is None:
        return None

    if rule.is_active:
        rule.is_active = False
    else:
        rule.next_run_date = _fast_forward_next_run_date_for_reactivation(
            rule.next_run_date,
            start_date=rule.start_date,
            end_date=rule.end_date,
            frequency=rule.frequency,
        )
        rule.is_active = True

    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule


def delete_recurring_rule(
    db: Session,
    current_user: User,
    recurring_id: int,
) -> bool:
    """Xóa vĩnh viễn mẫu định kỳ nhưng vẫn giữ nguyên toàn bộ giao dịch thực tế đã sinh trước đó (UC-35 / BR-33)."""
    rule = get_recurring_rule_by_id(db, current_user, recurring_id)
    if rule is None:
        return False

    db.delete(rule)
    db.commit()
    return True


def process_due_recurring_rules(
    db: Session,
    current_user: User,
) -> RecurringProcessResponse:
    """Quét các mẫu định kỳ đến hạn của user, sinh giao dịch thật nguyên tử và đảm bảo idempotent (UC-36 / BR-32)."""
    today = date.today()
    stmt = (
        select(RecurringTransaction)
        .where(
            RecurringTransaction.user_id == current_user.id,
            RecurringTransaction.is_active.is_(True),
            RecurringTransaction.next_run_date <= today,
        )
        .order_by(
            RecurringTransaction.next_run_date.asc(),
            RecurringTransaction.id.asc(),
        )
        .with_for_update()
    )
    due_rules = list(db.scalars(stmt).all())

    if not due_rules:
        return RecurringProcessResponse(
            processed_date=today,
            processed_rules_count=0,
            generated_transactions_count=0,
            deactivated_rules_count=0,
            transactions=[],
        )

    before_balances = capture_wallet_balances(
        db,
        current_user.id,
        [r.wallet_id for r in due_rules if r.wallet_id is not None],
    )

    generated_transactions: list[Transaction] = []
    processed_rules_count = 0
    deactivated_rules_count = 0

    for rule in due_rules:
        if rule.end_date is not None and rule.next_run_date > rule.end_date:
            rule.is_active = False
            deactivated_rules_count += 1
            db.add(rule)
            continue

        anchor_day = rule.start_date.day
        rule_generated = 0

        while (
            rule.is_active
            and rule.next_run_date <= today
            and rule_generated < MAX_CATCHUP_OCCURRENCES_PER_RULE
        ):
            run_date = rule.next_run_date
            if rule.end_date is not None and run_date > rule.end_date:
                rule.is_active = False
                deactivated_rules_count += 1
                break

            tx = Transaction(
                user_id=current_user.id,
                category_id=rule.category_id,
                wallet_id=rule.wallet_id,
                recurring_id=rule.id,
                amount=rule.amount,
                type=rule.type,
                description=rule.description,
                transaction_date=run_date,
            )
            db.add(tx)
            generated_transactions.append(tx)
            rule_generated += 1

            rule.last_run_date = run_date
            next_date = advance_date_by_frequency(
                run_date,
                rule.frequency,
                anchor_day=anchor_day,
            )
            rule.next_run_date = next_date

            if rule.end_date is not None and next_date > rule.end_date:
                rule.is_active = False
                deactivated_rules_count += 1
                break

        if rule_generated > 0:
            processed_rules_count += 1
        db.add(rule)

    assert_wallets_non_negative_after_flush(db, current_user.id, before_balances)
    db.commit()
    for tx in generated_transactions:
        db.refresh(tx)

    return RecurringProcessResponse(
        processed_date=today,
        processed_rules_count=processed_rules_count,
        generated_transactions_count=len(generated_transactions),
        deactivated_rules_count=deactivated_rules_count,
        transactions=[
            TransactionResponse.model_validate(tx) for tx in generated_transactions
        ],
    )
