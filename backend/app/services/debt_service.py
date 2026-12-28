"""Xử lý nghiệp vụ quản lý Sổ nợ cá nhân - Đi vay & Cho vay (UC-39..UC-44)."""

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from sqlalchemy import case, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.debt import Debt, DebtPayment
from app.models.user import User
from app.models.wallet import Wallet
from app.schemas.debt import (
    DebtCreate,
    DebtDetailResponse,
    DebtListResponse,
    DebtPaymentCreate,
    DebtPaymentResponse,
    DebtResponse,
    DebtStatus,
    DebtType,
    DebtUpdate,
)
from app.services.wallet_service import (
    assert_wallets_non_negative_after_flush,
    capture_wallet_balances,
)

TWO_PLACES = Decimal("0.01")
ZERO_DECIMAL = Decimal("0.00")
HUNDRED_DECIMAL = Decimal("100")


def _quantize_decimal(value: Decimal | int | None) -> Decimal:
    """Chuẩn hóa giá trị tiền tệ/phần trăm về Decimal có đúng 2 chữ số thập phân."""
    if value is None:
        return ZERO_DECIMAL
    return Decimal(value).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


class DebtInvalidDateRangeError(Exception):
    """Ngoại lệ phát sinh khi due_date nhỏ hơn start_date (BR-34)."""


class DebtWalletNotFoundError(Exception):
    """Ngoại lệ phát sinh khi ví liên kết không tồn tại hoặc không thuộc về user (BR-01)."""


class DebtNotFoundError(Exception):
    """Ngoại lệ phát sinh khi khoản nợ không tồn tại hoặc không thuộc về user (BR-01)."""


class DebtPrincipalBelowPaidError(Exception):
    """Ngoại lệ phát sinh khi cập nhật giảm principal_amount thấp hơn tổng tiền đã thanh toán (BR-37)."""


class DebtPaymentExceedsRemainingError(Exception):
    """Ngoại lệ phát sinh khi số tiền thanh toán vượt quá dư nợ còn lại hoặc khoản nợ đã tất toán (BR-35)."""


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
        raise DebtWalletNotFoundError("Không tìm thấy ví")


def _compute_is_overdue(status: str, due_date: date | None) -> bool:
    """Xác định khoản nợ có đang bị quá hạn thanh toán hay không (BR-38)."""
    if status != "ongoing" or due_date is None:
        return False
    return due_date < date.today()


def _build_debt_response(
    debt: Debt,
    *,
    paid_amount: Decimal = ZERO_DECIMAL,
) -> DebtResponse:
    """Xây dựng phản hồi khoản nợ chuẩn hóa kèm số đã trả, dư nợ còn lại và cờ quá hạn."""
    principal_val = _quantize_decimal(debt.principal_amount)
    paid_val = _quantize_decimal(paid_amount)
    remaining_val = _quantize_decimal(principal_val - paid_val)
    progress_pct = (paid_val * HUNDRED_DECIMAL / principal_val).quantize(
        TWO_PLACES,
        rounding=ROUND_HALF_UP,
    )

    return DebtResponse(
        id=debt.id,
        wallet_id=debt.wallet_id,
        person_name=debt.person_name,
        type=debt.type,  # type: ignore[arg-type]
        principal_amount=principal_val,
        paid_amount=paid_val,
        remaining_amount=remaining_val,
        progress_percentage=progress_pct,
        start_date=debt.start_date,
        due_date=debt.due_date,
        description=debt.description,
        status=debt.status,  # type: ignore[arg-type]
        is_overdue=_compute_is_overdue(debt.status, debt.due_date),
        created_at=debt.created_at,
    )


def _build_debt_payment_response(payment: DebtPayment) -> DebtPaymentResponse:
    """Chuẩn hóa phản hồi một đợt thanh toán nợ (loại bỏ user_id và định dạng 2 chữ số thập phân)."""
    return DebtPaymentResponse(
        id=payment.id,
        debt_id=payment.debt_id,
        wallet_id=payment.wallet_id,
        amount=_quantize_decimal(payment.amount),
        payment_date=payment.payment_date,
        note=payment.note,
        created_at=payment.created_at,
    )


def _build_debt_detail_response(
    debt: Debt,
    payments: list[DebtPayment],
) -> DebtDetailResponse:
    """Xây dựng phản hồi chi tiết khoản nợ kèm danh sách lịch sử các đợt thanh toán đồng nhất số liệu."""
    payment_items = [_build_debt_payment_response(p) for p in payments]
    paid_val = sum((p.amount for p in payment_items), ZERO_DECIMAL)
    base_resp = _build_debt_response(debt, paid_amount=paid_val)
    return DebtDetailResponse(
        **base_resp.model_dump(),
        payments=payment_items,
    )


def create_debt(
    db: Session,
    current_user: User,
    data: DebtCreate,
) -> DebtResponse:
    """Ghi nhận một khoản Cho vay (lend) hoặc Đi vay (borrow) mới cho người dùng hiện tại (UC-39)."""
    if data.due_date is not None and data.due_date < data.start_date:
        raise DebtInvalidDateRangeError("due_date không được nhỏ hơn start_date")

    _verify_user_wallet(db, current_user, data.wallet_id)
    before_balances = (
        capture_wallet_balances(db, current_user.id, [data.wallet_id])
        if data.type == "lend" and data.wallet_id is not None
        else {}
    )

    debt = Debt(
        user_id=current_user.id,
        wallet_id=data.wallet_id,
        person_name=data.person_name,
        type=data.type,
        principal_amount=data.principal_amount,
        start_date=data.start_date,
        due_date=data.due_date,
        description=data.description,
        status="ongoing",
    )
    db.add(debt)
    try:
        if before_balances:
            assert_wallets_non_negative_after_flush(
                db, current_user.id, before_balances
            )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if data.wallet_id is not None:
            _verify_user_wallet(db, current_user, data.wallet_id)
        raise DebtInvalidDateRangeError("Dữ liệu khoản nợ không hợp lệ") from exc

    db.refresh(debt)
    return _build_debt_response(debt, paid_amount=ZERO_DECIMAL)


def _escape_like_pattern(raw_keyword: str) -> str:
    """Escape các ký tự đại diện SQL LIKE (\\, %, _) để tìm kiếm chuỗi nguyên bản."""
    return (
        raw_keyword.replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_")
    )


def get_debts(
    db: Session,
    current_user: User,
    *,
    debt_type: DebtType | None = None,
    status_filter: DebtStatus | None = None,
    is_overdue: bool | None = None,
    wallet_id: int | None = None,
    keyword: str | None = None,
) -> DebtListResponse:
    """Lấy danh sách sổ nợ kèm tổng hợp Phải thu, Phải trả, Dư nợ ròng không bị N+1 query (UC-40)."""
    today = date.today()
    conditions: list[Any] = [Debt.user_id == current_user.id]

    if debt_type is not None:
        conditions.append(Debt.type == debt_type)
    if status_filter is not None:
        conditions.append(Debt.status == status_filter)
    if wallet_id is not None:
        conditions.append(Debt.wallet_id == wallet_id)
    if is_overdue is True:
        conditions.append(Debt.status == "ongoing")
        conditions.append(Debt.due_date.is_not(None))
        conditions.append(Debt.due_date < today)
    elif is_overdue is False:
        conditions.append(
            or_(
                Debt.status != "ongoing",
                Debt.due_date.is_(None),
                Debt.due_date >= today,
            )
        )
    if keyword is not None:
        cleaned_kw = keyword.strip()
        if cleaned_kw:
            escaped = _escape_like_pattern(cleaned_kw)
            pattern = f"%{escaped}%"
            conditions.append(
                or_(
                    Debt.person_name.ilike(pattern, escape="\\"),
                    Debt.description.ilike(pattern, escape="\\"),
                )
            )

    # Sắp xếp ưu tiên: ongoing lên trước settled -> có hạn trả (quá hạn/gần nhất) lên trước không hạn -> mới nhất
    status_rank = case((Debt.status == "ongoing", 0), else_=1)
    due_null_rank = case((Debt.due_date.is_(None), 1), else_=0)

    stmt = (
        select(Debt)
        .where(*conditions)
        .order_by(
            status_rank.asc(),
            due_null_rank.asc(),
            Debt.due_date.asc(),
            Debt.start_date.desc(),
            Debt.id.desc(),
        )
    )
    debts = list(db.scalars(stmt).all())

    if not debts:
        return DebtListResponse(
            total=0,
            ongoing_count=0,
            settled_count=0,
            overdue_count=0,
            total_receivable=ZERO_DECIMAL,
            total_payable=ZERO_DECIMAL,
            net_debt_position=ZERO_DECIMAL,
            items=[],
        )

    debt_ids = [d.id for d in debts]
    paid_stmt = (
        select(
            DebtPayment.debt_id,
            func.coalesce(func.sum(DebtPayment.amount), 0),
        )
        .where(
            DebtPayment.user_id == current_user.id,
            DebtPayment.debt_id.in_(debt_ids),
        )
        .group_by(DebtPayment.debt_id)
    )
    paid_map: dict[int, Decimal] = {
        d_id: _quantize_decimal(total_paid)
        for d_id, total_paid in db.execute(paid_stmt).all()
    }

    items: list[DebtResponse] = []
    ongoing_count = 0
    settled_count = 0
    overdue_count = 0
    total_receivable = ZERO_DECIMAL
    total_payable = ZERO_DECIMAL

    for debt in debts:
        paid_val = paid_map.get(debt.id, ZERO_DECIMAL)
        item = _build_debt_response(debt, paid_amount=paid_val)
        items.append(item)

        if item.status == "ongoing":
            ongoing_count += 1
            if item.type == "lend":
                total_receivable = _quantize_decimal(
                    total_receivable + item.remaining_amount
                )
            else:
                total_payable = _quantize_decimal(
                    total_payable + item.remaining_amount
                )
        else:
            settled_count += 1

        if item.is_overdue:
            overdue_count += 1

    net_position = _quantize_decimal(total_receivable - total_payable)

    return DebtListResponse(
        total=len(items),
        ongoing_count=ongoing_count,
        settled_count=settled_count,
        overdue_count=overdue_count,
        total_receivable=total_receivable,
        total_payable=total_payable,
        net_debt_position=net_position,
        items=items,
    )


def _list_debt_payments(
    db: Session,
    current_user: User,
    debt_id: int,
) -> list[DebtPayment]:
    """Lấy danh sách các đợt thanh toán của một khoản nợ theo trình tự thời gian (payment_date ASC, id ASC)."""
    payments_stmt = (
        select(DebtPayment)
        .where(
            DebtPayment.debt_id == debt_id,
            DebtPayment.user_id == current_user.id,
        )
        .order_by(
            DebtPayment.payment_date.asc(),
            DebtPayment.id.asc(),
        )
    )
    return list(db.scalars(payments_stmt).all())


def get_debt_detail(
    db: Session,
    current_user: User,
    debt_id: int,
) -> DebtDetailResponse:
    """Lấy chi tiết một khoản nợ của user kèm lịch sử từng đợt thanh toán theo trình tự thời gian (UC-41)."""
    debt_stmt = select(Debt).where(
        Debt.id == debt_id,
        Debt.user_id == current_user.id,
    )
    debt = db.scalar(debt_stmt)
    if debt is None:
        raise DebtNotFoundError("Không tìm thấy khoản nợ")

    payments = _list_debt_payments(db, current_user, debt.id)
    return _build_debt_detail_response(debt, payments)


def _get_debt_paid_amount(
    db: Session,
    current_user: User,
    debt_id: int,
) -> Decimal:
    """Tính tổng số tiền đã thanh toán của một khoản nợ thuộc về user hiện tại."""
    paid_stmt = select(func.coalesce(func.sum(DebtPayment.amount), 0)).where(
        DebtPayment.debt_id == debt_id,
        DebtPayment.user_id == current_user.id,
    )
    return _quantize_decimal(db.scalar(paid_stmt))


def update_debt(
    db: Session,
    current_user: User,
    debt_id: int,
    data: DebtUpdate,
) -> DebtResponse:
    """Cập nhật thông tin khoản nợ, bảo vệ trần đã trả (BR-37) và tự động đồng bộ trạng thái tất toán (BR-36) (UC-42)."""
    debt_stmt = (
        select(Debt)
        .where(
            Debt.id == debt_id,
            Debt.user_id == current_user.id,
        )
        .with_for_update()
    )
    debt = db.scalar(debt_stmt)
    if debt is None:
        raise DebtNotFoundError("Không tìm thấy khoản nợ")

    updates = data.model_dump(exclude_unset=True)
    paid_val = _get_debt_paid_amount(db, current_user, debt.id)

    new_start_date: date = updates.get("start_date", debt.start_date)
    new_due_date: date | None = (
        updates["due_date"] if "due_date" in updates else debt.due_date
    )
    if new_due_date is not None and new_due_date < new_start_date:
        raise DebtInvalidDateRangeError("due_date không được nhỏ hơn start_date")

    new_principal = (
        _quantize_decimal(updates["principal_amount"])
        if "principal_amount" in updates
        else _quantize_decimal(debt.principal_amount)
    )
    if new_principal < paid_val:
        raise DebtPrincipalBelowPaidError(
            "Số tiền gốc không được nhỏ hơn tổng số tiền đã thanh toán"
        )

    if "wallet_id" in updates and updates["wallet_id"] != debt.wallet_id:
        _verify_user_wallet(db, current_user, updates["wallet_id"])

    old_wallet_id = debt.wallet_id
    new_wallet_id = updates.get("wallet_id", old_wallet_id)
    before_balances = capture_wallet_balances(
        db, current_user.id, [old_wallet_id, new_wallet_id]
    )

    for field_name, field_value in updates.items():
        setattr(debt, field_name, field_value)

    # BR-36: Tự động chuyển sang 'settled' nếu gốc == đã trả, hoặc mở lại 'ongoing' nếu gốc > đã trả
    debt.status = "settled" if new_principal == paid_val else "ongoing"

    try:
        assert_wallets_non_negative_after_flush(
            db, current_user.id, before_balances
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if "wallet_id" in updates and updates["wallet_id"] is not None:
            _verify_user_wallet(db, current_user, updates["wallet_id"])
        raise DebtInvalidDateRangeError("Dữ liệu cập nhật khoản nợ không hợp lệ") from exc

    db.refresh(debt)
    return _build_debt_response(debt, paid_amount=paid_val)


def record_debt_payment(
    db: Session,
    current_user: User,
    debt_id: int,
    data: DebtPaymentCreate,
) -> DebtDetailResponse:
    """Ghi nhận một đợt trả nợ / thu nợ, kiểm tra trần dư nợ (BR-35) và tự động tất toán khi trả đủ 100% (BR-36) (UC-43)."""
    debt_stmt = (
        select(Debt)
        .where(
            Debt.id == debt_id,
            Debt.user_id == current_user.id,
        )
        .with_for_update()
    )
    debt = db.scalar(debt_stmt)
    if debt is None:
        raise DebtNotFoundError("Không tìm thấy khoản nợ")

    principal_val = _quantize_decimal(debt.principal_amount)
    current_paid = _get_debt_paid_amount(db, current_user, debt.id)
    remaining_val = _quantize_decimal(principal_val - current_paid)
    payment_amount = _quantize_decimal(data.amount)

    if debt.status == "settled" or remaining_val <= ZERO_DECIMAL:
        raise DebtPaymentExceedsRemainingError("Khoản nợ này đã được tất toán đủ")

    if payment_amount > remaining_val:
        raise DebtPaymentExceedsRemainingError(
            "Số tiền thanh toán không được vượt quá dư nợ còn lại"
        )

    _verify_user_wallet(db, current_user, data.wallet_id)
    before_balances = (
        capture_wallet_balances(db, current_user.id, [data.wallet_id])
        if debt.type == "borrow" and data.wallet_id is not None
        else {}
    )

    payment = DebtPayment(
        debt_id=debt.id,
        user_id=current_user.id,
        wallet_id=data.wallet_id,
        amount=payment_amount,
        payment_date=data.payment_date,
        note=data.note,
    )
    db.add(payment)

    new_paid = _quantize_decimal(current_paid + payment_amount)
    if new_paid == principal_val:
        debt.status = "settled"

    try:
        if before_balances:
            assert_wallets_non_negative_after_flush(
                db, current_user.id, before_balances
            )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if data.wallet_id is not None:
            _verify_user_wallet(db, current_user, data.wallet_id)
        raise DebtPaymentExceedsRemainingError(
            "Dữ liệu đợt thanh toán nợ không hợp lệ"
        ) from exc

    db.refresh(debt)
    payments = _list_debt_payments(db, current_user, debt.id)
    return _build_debt_detail_response(debt, payments)


def delete_debt(
    db: Session,
    current_user: User,
    debt_id: int,
) -> None:
    """Xóa vĩnh viễn khoản nợ của user hiện tại kèm toàn bộ lịch sử thanh toán con (ON DELETE CASCADE) (UC-44)."""
    debt_stmt = select(Debt).where(
        Debt.id == debt_id,
        Debt.user_id == current_user.id,
    )
    debt = db.scalar(debt_stmt)
    if debt is None:
        raise DebtNotFoundError("Không tìm thấy khoản nợ")

    payment_wallet_ids = list(
        db.scalars(
            select(DebtPayment.wallet_id).where(
                DebtPayment.debt_id == debt.id,
                DebtPayment.user_id == current_user.id,
                DebtPayment.wallet_id.is_not(None),
            )
        ).all()
    )
    before_balances = capture_wallet_balances(
        db, current_user.id, [debt.wallet_id, *payment_wallet_ids]
    )

    db.delete(debt)
    assert_wallets_non_negative_after_flush(db, current_user.id, before_balances)
    db.commit()
