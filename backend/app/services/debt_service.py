"""Xử lý nghiệp vụ quản lý Sổ nợ cá nhân - Đi vay & Cho vay (UC-39)."""

from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.debt import Debt
from app.models.user import User
from app.models.wallet import Wallet
from app.schemas.debt import DebtCreate, DebtResponse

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


def create_debt(
    db: Session,
    current_user: User,
    data: DebtCreate,
) -> DebtResponse:
    """Ghi nhận một khoản Cho vay (lend) hoặc Đi vay (borrow) mới cho người dùng hiện tại (UC-39)."""
    if data.due_date is not None and data.due_date < data.start_date:
        raise DebtInvalidDateRangeError("due_date không được nhỏ hơn start_date")

    _verify_user_wallet(db, current_user, data.wallet_id)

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
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if data.wallet_id is not None:
            _verify_user_wallet(db, current_user, data.wallet_id)
        raise DebtInvalidDateRangeError("Dữ liệu khoản nợ không hợp lệ") from exc

    db.refresh(debt)
    return _build_debt_response(debt, paid_amount=ZERO_DECIMAL)
