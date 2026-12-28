"""Xử lý nghiệp vụ quản lý ví / nguồn tiền và chuyển tiền nội bộ (UC-24 -> UC-28)."""

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Literal

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.debt import Debt, DebtPayment
from app.models.recurring_transaction import RecurringTransaction
from app.models.transaction import Transaction
from app.models.user import User
from app.models.wallet import Wallet
from app.models.wallet_transfer import WalletTransfer
from app.schemas.wallet import (
    WalletCreate,
    WalletListResponse,
    WalletResponse,
    WalletTransferCreate,
    WalletUpdate,
)

TWO_PLACES = Decimal("0.01")
ZERO_DECIMAL = Decimal("0.00")


def _quantize_decimal(value: Decimal | int | None) -> Decimal:
    """Chuẩn hóa giá trị tiền tệ về Decimal có đúng 2 chữ số thập phân."""
    if value is None:
        return ZERO_DECIMAL
    return Decimal(value).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


class WalletAlreadyExistsError(Exception):
    """Ngoại lệ phát sinh khi tên ví đã tồn tại trong tài khoản của user (BR-24)."""


class WalletInUseError(Exception):
    """Ngoại lệ phát sinh khi xóa ví đã phát sinh giao dịch hoặc dữ liệu tham chiếu (BR-26)."""


class WalletNotFoundError(Exception):
    """Ngoại lệ phát sinh khi ví không tồn tại hoặc không thuộc quyền sở hữu của user."""


class SameWalletTransferError(Exception):
    """Ngoại lệ phát sinh khi ví nguồn và ví đích trùng nhau (BR-27)."""


class WalletTransferNotFoundError(Exception):
    """Ngoại lệ phát sinh khi giao dịch chuyển ví không tồn tại hoặc không thuộc user."""


class InsufficientWalletBalanceError(Exception):
    """Ngoại lệ phát sinh khi giao dịch hoặc chỉnh sửa làm số dư thực tế của ví bị âm (BR-25)."""


def _format_space_money(value: Decimal) -> str:
    """Định dạng số tiền ngăn cách nhóm 3 chữ số bằng dấu cách (ví dụ: 1 000 000 ₫)."""
    quantized = _quantize_decimal(value)
    sign = "-" if quantized < ZERO_DECIMAL else ""
    abs_val = abs(quantized)
    if abs_val == abs_val.to_integral_value():
        int_str = f"{int(abs_val):,}".replace(",", " ")
        return f"{sign}{int_str} ₫"
    int_part, frac_part = f"{abs_val:.2f}".split(".")
    int_str = f"{int(int_part):,}".replace(",", " ")
    return f"{sign}{int_str}.{frac_part} ₫"


def wallet_is_in_use(db: Session, wallet_id: int) -> bool:
    """Kiểm tra ví có đang được giao dịch hoặc lệnh chuyển tiền tham chiếu hay không."""
    tx_count_stmt = (
        select(func.count())
        .select_from(Transaction)
        .where(Transaction.wallet_id == wallet_id)
    )
    if (db.scalar(tx_count_stmt) or 0) > 0:
        return True

    transfer_count_stmt = (
        select(func.count())
        .select_from(WalletTransfer)
        .where(
            or_(
                WalletTransfer.from_wallet_id == wallet_id,
                WalletTransfer.to_wallet_id == wallet_id,
            )
        )
    )
    if (db.scalar(transfer_count_stmt) or 0) > 0:
        return True

    recurring_count_stmt = (
        select(func.count())
        .select_from(RecurringTransaction)
        .where(RecurringTransaction.wallet_id == wallet_id)
    )
    if (db.scalar(recurring_count_stmt) or 0) > 0:
        return True

    debt_count_stmt = (
        select(func.count())
        .select_from(Debt)
        .where(Debt.wallet_id == wallet_id)
    )
    if (db.scalar(debt_count_stmt) or 0) > 0:
        return True

    debt_pay_count_stmt = (
        select(func.count())
        .select_from(DebtPayment)
        .where(DebtPayment.wallet_id == wallet_id)
    )
    return (db.scalar(debt_pay_count_stmt) or 0) > 0


def _compute_wallet_net_changes(
    db: Session,
    user_id: int,
    wallet_ids: list[int] | None = None,
) -> dict[int, Decimal]:
    """Tính biến động dòng tiền ròng của từng ví từ giao dịch thu/chi và chuyển tiền nội bộ (BR-25)."""
    if wallet_ids is not None and not wallet_ids:
        return {}

    tx_conditions: list[Any] = [
        Transaction.user_id == user_id,
        Transaction.wallet_id.is_not(None),
    ]
    if wallet_ids is not None:
        tx_conditions.append(Transaction.wallet_id.in_(wallet_ids))

    tx_stmt = (
        select(
            Transaction.wallet_id,
            Transaction.type,
            func.coalesce(func.sum(Transaction.amount), 0),
        )
        .where(*tx_conditions)
        .group_by(Transaction.wallet_id, Transaction.type)
    )

    net_map: dict[int, Decimal] = {}
    for w_id, tx_type, total_amount in db.execute(tx_stmt).all():
        if w_id is None:
            continue
        delta = _quantize_decimal(total_amount)
        current_net = net_map.get(w_id, ZERO_DECIMAL)
        if tx_type == "income":
            net_map[w_id] = _quantize_decimal(current_net + delta)
        else:
            net_map[w_id] = _quantize_decimal(current_net - delta)

    out_conditions: list[Any] = [WalletTransfer.user_id == user_id]
    in_conditions: list[Any] = [WalletTransfer.user_id == user_id]
    if wallet_ids is not None:
        out_conditions.append(WalletTransfer.from_wallet_id.in_(wallet_ids))
        in_conditions.append(WalletTransfer.to_wallet_id.in_(wallet_ids))

    out_stmt = (
        select(
            WalletTransfer.from_wallet_id,
            func.coalesce(func.sum(WalletTransfer.amount), 0),
        )
        .where(*out_conditions)
        .group_by(WalletTransfer.from_wallet_id)
    )
    for w_id, total_out in db.execute(out_stmt).all():
        delta = _quantize_decimal(total_out)
        net_map[w_id] = _quantize_decimal(net_map.get(w_id, ZERO_DECIMAL) - delta)

    in_stmt = (
        select(
            WalletTransfer.to_wallet_id,
            func.coalesce(func.sum(WalletTransfer.amount), 0),
        )
        .where(*in_conditions)
        .group_by(WalletTransfer.to_wallet_id)
    )
    for w_id, total_in in db.execute(in_stmt).all():
        delta = _quantize_decimal(total_in)
        net_map[w_id] = _quantize_decimal(net_map.get(w_id, ZERO_DECIMAL) + delta)

    # Biến động từ gốc Sổ nợ: Đi vay (borrow) nhận tiền vào ví (+), Cho vay (lend) xuất tiền khỏi ví (-)
    debt_conditions: list[Any] = [
        Debt.user_id == user_id,
        Debt.wallet_id.is_not(None),
    ]
    if wallet_ids is not None:
        debt_conditions.append(Debt.wallet_id.in_(wallet_ids))

    debt_stmt = (
        select(
            Debt.wallet_id,
            Debt.type,
            func.coalesce(func.sum(Debt.principal_amount), 0),
        )
        .where(*debt_conditions)
        .group_by(Debt.wallet_id, Debt.type)
    )
    for w_id, debt_type, total_principal in db.execute(debt_stmt).all():
        if w_id is None:
            continue
        delta = _quantize_decimal(total_principal)
        current_net = net_map.get(w_id, ZERO_DECIMAL)
        if debt_type == "borrow":
            net_map[w_id] = _quantize_decimal(current_net + delta)
        else:
            net_map[w_id] = _quantize_decimal(current_net - delta)

    # Biến động từ các đợt thanh toán nợ: Thu nợ khoản cho vay (lend) cộng ví (+), Trả nợ khoản đi vay (borrow) trừ ví (-)
    pay_conditions: list[Any] = [
        DebtPayment.user_id == user_id,
        DebtPayment.wallet_id.is_not(None),
    ]
    if wallet_ids is not None:
        pay_conditions.append(DebtPayment.wallet_id.in_(wallet_ids))

    pay_stmt = (
        select(
            DebtPayment.wallet_id,
            Debt.type,
            func.coalesce(func.sum(DebtPayment.amount), 0),
        )
        .join(
            Debt,
            (Debt.id == DebtPayment.debt_id) & (Debt.user_id == DebtPayment.user_id),
        )
        .where(*pay_conditions)
        .group_by(DebtPayment.wallet_id, Debt.type)
    )
    for w_id, debt_type, total_paid in db.execute(pay_stmt).all():
        if w_id is None:
            continue
        delta = _quantize_decimal(total_paid)
        current_net = net_map.get(w_id, ZERO_DECIMAL)
        if debt_type == "lend":
            net_map[w_id] = _quantize_decimal(current_net + delta)
        else:
            net_map[w_id] = _quantize_decimal(current_net - delta)

    return net_map


def capture_wallet_balances(
    db: Session,
    user_id: int,
    wallet_ids: list[int | None],
) -> dict[int, Decimal]:
    """Khóa dòng các ví liên quan và chụp lại số dư hiện tại trước khi ghi biến động dòng tiền."""
    clean_ids = sorted({w_id for w_id in wallet_ids if w_id is not None})
    if not clean_ids:
        return {}

    wallets = list(
        db.scalars(
            select(Wallet)
            .where(Wallet.user_id == user_id, Wallet.id.in_(clean_ids))
            .order_by(Wallet.id.asc())
            .with_for_update()
        ).all()
    )
    if not wallets:
        return {}

    found_ids = [w.id for w in wallets]
    net_map = _compute_wallet_net_changes(db, user_id, found_ids)
    return {
        w.id: _quantize_decimal(
            _quantize_decimal(w.initial_balance) + net_map.get(w.id, ZERO_DECIMAL)
        )
        for w in wallets
    }


def assert_wallets_non_negative_after_flush(
    db: Session,
    user_id: int,
    before_balances: dict[int, Decimal],
) -> None:
    """Đảm bảo sau khi flush biến động, không có ví nào bị tụt xuống số dư âm (BR-25)."""
    if not before_balances:
        return

    db.flush()
    target_ids = sorted(before_balances.keys())
    wallets = list(
        db.scalars(
            select(Wallet)
            .where(Wallet.user_id == user_id, Wallet.id.in_(target_ids))
            .order_by(Wallet.id.asc())
        ).all()
    )
    net_map = _compute_wallet_net_changes(db, user_id, target_ids)

    for wallet in wallets:
        old_bal = before_balances.get(wallet.id, ZERO_DECIMAL)
        new_bal = _quantize_decimal(
            _quantize_decimal(wallet.initial_balance)
            + net_map.get(wallet.id, ZERO_DECIMAL)
        )
        if new_bal < ZERO_DECIMAL and new_bal <= old_bal:
            db.rollback()
            available = max(ZERO_DECIMAL, old_bal)
            raise InsufficientWalletBalanceError(
                f'Số dư ví "{wallet.name}" không đủ (hiện còn {_format_space_money(available)}), không thể để số dư ví bị âm'
            )


def create_wallet(
    db: Session,
    current_user: User,
    data: WalletCreate,
) -> Wallet:
    """Tạo mới một ví/nguồn tiền thuộc về người dùng hiện tại (UC-24)."""
    stmt = select(Wallet).where(
        Wallet.user_id == current_user.id,
        Wallet.name == data.name,
    )
    if db.scalar(stmt) is not None:
        raise WalletAlreadyExistsError("Ví cùng tên đã tồn tại")

    wallet = Wallet(
        user_id=current_user.id,
        name=data.name,
        type=data.type,
        initial_balance=data.initial_balance,
        icon=data.icon,
        color=data.color,
    )
    db.add(wallet)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise WalletAlreadyExistsError("Ví cùng tên đã tồn tại") from exc

    db.refresh(wallet)
    wallet.current_balance = _quantize_decimal(wallet.initial_balance)
    return wallet


def get_wallets(
    db: Session,
    current_user: User,
    *,
    include_archived: bool = True,
) -> WalletListResponse:
    """Lấy danh sách ví kèm số dư thực tế từng ví và tổng tài sản trên các ví đang hoạt động (UC-25)."""
    all_stmt = (
        select(Wallet)
        .where(Wallet.user_id == current_user.id)
        .order_by(Wallet.id.asc())
    )
    all_wallets = list(db.scalars(all_stmt).all())
    if not all_wallets:
        return WalletListResponse(total_balance=ZERO_DECIMAL, items=[])

    net_changes = _compute_wallet_net_changes(
        db,
        current_user.id,
        [w.id for w in all_wallets],
    )

    total_active_balance = ZERO_DECIMAL
    visible_items: list[WalletResponse] = []
    for wallet in all_wallets:
        net_delta = net_changes.get(wallet.id, ZERO_DECIMAL)
        wallet.current_balance = _quantize_decimal(
            _quantize_decimal(wallet.initial_balance) + net_delta
        )
        if not wallet.is_archived:
            total_active_balance = _quantize_decimal(
                total_active_balance + wallet.current_balance
            )
        if include_archived or not wallet.is_archived:
            visible_items.append(WalletResponse.model_validate(wallet))

    return WalletListResponse(
        total_balance=total_active_balance,
        items=visible_items,
    )


def get_wallet_by_id(
    db: Session,
    current_user: User,
    wallet_id: int,
) -> Wallet | None:
    """Tìm ví theo id thuộc về chính người dùng hiện tại kèm số dư thực tế (UC-25)."""
    stmt = select(Wallet).where(
        Wallet.id == wallet_id,
        Wallet.user_id == current_user.id,
    )
    wallet = db.scalars(stmt).first()
    if wallet is None:
        return None

    net_changes = _compute_wallet_net_changes(db, current_user.id, [wallet.id])
    net_delta = net_changes.get(wallet.id, ZERO_DECIMAL)
    wallet.current_balance = _quantize_decimal(
        _quantize_decimal(wallet.initial_balance) + net_delta
    )
    return wallet


def update_wallet(
    db: Session,
    current_user: User,
    wallet_id: int,
    data: WalletUpdate,
) -> Wallet | None:
    """Cập nhật thông tin ví thuộc về người dùng hiện tại kèm tính lại số dư thực tế (UC-26)."""
    stmt = select(Wallet).where(
        Wallet.id == wallet_id,
        Wallet.user_id == current_user.id,
    )
    wallet = db.scalars(stmt).first()
    if wallet is None:
        return None

    updates = data.model_dump(exclude_unset=True)
    new_name = updates.get("name", wallet.name)

    if new_name != wallet.name:
        dup_stmt = select(Wallet.id).where(
            Wallet.user_id == current_user.id,
            Wallet.name == new_name,
            Wallet.id != wallet.id,
        )
        if db.scalar(dup_stmt) is not None:
            raise WalletAlreadyExistsError("Ví cùng tên đã tồn tại")

    before_balances = (
        capture_wallet_balances(db, current_user.id, [wallet.id])
        if "initial_balance" in updates
        else {}
    )

    for field_name, value in updates.items():
        setattr(wallet, field_name, value)

    db.add(wallet)
    try:
        if before_balances:
            assert_wallets_non_negative_after_flush(
                db, current_user.id, before_balances
            )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise WalletAlreadyExistsError("Ví cùng tên đã tồn tại") from exc

    db.refresh(wallet)
    net_changes = _compute_wallet_net_changes(db, current_user.id, [wallet.id])
    net_delta = net_changes.get(wallet.id, ZERO_DECIMAL)
    wallet.current_balance = _quantize_decimal(
        _quantize_decimal(wallet.initial_balance) + net_delta
    )
    return wallet


def delete_wallet(
    db: Session,
    current_user: User,
    wallet_id: int,
) -> bool:
    """Xóa vĩnh viễn ví thuộc về người dùng hiện tại nếu chưa phát sinh dữ liệu tham chiếu (UC-27)."""
    stmt = select(Wallet).where(
        Wallet.id == wallet_id,
        Wallet.user_id == current_user.id,
    )
    wallet = db.scalars(stmt).first()
    if wallet is None:
        return False

    if wallet_is_in_use(db, wallet.id):
        raise WalletInUseError(
            "Không thể xóa ví đang có giao dịch sử dụng; hãy dùng chức năng lưu trữ ví"
        )

    db.delete(wallet)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise WalletInUseError(
            "Không thể xóa ví đang có dữ liệu tham chiếu; hãy dùng chức năng lưu trữ ví"
        ) from exc

    return True


def create_wallet_transfer(
    db: Session,
    current_user: User,
    data: WalletTransferCreate,
) -> WalletTransfer:
    """Thực hiện chuyển tiền nội bộ nguyên tử giữa 2 ví của cùng người dùng (UC-28 / BR-27)."""
    if data.from_wallet_id == data.to_wallet_id:
        raise SameWalletTransferError("Ví nguồn và ví đích phải khác nhau")

    owned_ids = set(
        db.scalars(
            select(Wallet.id).where(
                Wallet.user_id == current_user.id,
                Wallet.id.in_([data.from_wallet_id, data.to_wallet_id]),
            )
        ).all()
    )
    if data.from_wallet_id not in owned_ids or data.to_wallet_id not in owned_ids:
        raise WalletNotFoundError("Không tìm thấy ví nguồn hoặc ví đích")

    before_balances = capture_wallet_balances(
        db, current_user.id, [data.from_wallet_id]
    )

    transfer = WalletTransfer(
        user_id=current_user.id,
        from_wallet_id=data.from_wallet_id,
        to_wallet_id=data.to_wallet_id,
        amount=data.amount,
        description=data.description,
        transfer_date=data.transfer_date,
    )
    db.add(transfer)
    try:
        assert_wallets_non_negative_after_flush(
            db, current_user.id, before_balances
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise WalletNotFoundError("Không tìm thấy ví nguồn hoặc ví đích") from exc

    db.refresh(transfer)
    return transfer


def get_wallet_transfers(
    db: Session,
    current_user: User,
    *,
    page: int = 1,
    page_size: int = 20,
    order: Literal["asc", "desc"] = "desc",
    wallet_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> tuple[list[WalletTransfer], int]:
    """Lấy danh sách lịch sử chuyển tiền nội bộ giữa các ví của người dùng hiện tại (UC-28)."""
    conditions: list[Any] = [WalletTransfer.user_id == current_user.id]
    if wallet_id is not None:
        conditions.append(
            or_(
                WalletTransfer.from_wallet_id == wallet_id,
                WalletTransfer.to_wallet_id == wallet_id,
            )
        )
    if date_from is not None:
        conditions.append(WalletTransfer.transfer_date >= date_from)
    if date_to is not None:
        conditions.append(WalletTransfer.transfer_date <= date_to)

    count_stmt = (
        select(func.count())
        .select_from(WalletTransfer)
        .where(*conditions)
    )
    total = db.scalar(count_stmt) or 0

    if order == "asc":
        order_clauses = (WalletTransfer.transfer_date.asc(), WalletTransfer.id.asc())
    else:
        order_clauses = (WalletTransfer.transfer_date.desc(), WalletTransfer.id.desc())

    list_stmt = (
        select(WalletTransfer)
        .where(*conditions)
        .order_by(*order_clauses)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = list(db.scalars(list_stmt).all())
    return items, total


def delete_wallet_transfer(
    db: Session,
    current_user: User,
    transfer_id: int,
) -> None:
    """Xóa một giao dịch chuyển ví nội bộ bị nhập nhầm và hoàn lại số dư động hai ví (UC-28)."""
    stmt = select(WalletTransfer).where(
        WalletTransfer.id == transfer_id,
        WalletTransfer.user_id == current_user.id,
    )
    transfer = db.scalars(stmt).first()
    if transfer is None:
        raise WalletTransferNotFoundError("Không tìm thấy giao dịch chuyển ví")

    before_balances = capture_wallet_balances(
        db, current_user.id, [transfer.to_wallet_id]
    )
    db.delete(transfer)
    assert_wallets_non_negative_after_flush(db, current_user.id, before_balances)
    db.commit()
