"""Xử lý nghiệp vụ quản lý ví / nguồn tiền của người dùng (UC-24 -> UC-27)."""

from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.transaction import Transaction
from app.models.user import User
from app.models.wallet import Wallet
from app.schemas.wallet import (
    WalletCreate,
    WalletListResponse,
    WalletResponse,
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


def wallet_is_in_use(db: Session, wallet_id: int) -> bool:
    """Kiểm tra ví có đang được giao dịch (hoặc dữ liệu nghiệp vụ khác) tham chiếu hay không."""
    tx_count_stmt = (
        select(func.count())
        .select_from(Transaction)
        .where(Transaction.wallet_id == wallet_id)
    )
    return (db.scalar(tx_count_stmt) or 0) > 0


def _compute_wallet_net_changes(
    db: Session,
    user_id: int,
    wallet_ids: list[int] | None = None,
) -> dict[int, Decimal]:
    """Tính biến động dòng tiền ròng của từng ví từ giao dịch (và mở rộng cho chuyển ví / sổ nợ)."""
    conditions = [
        Transaction.user_id == user_id,
        Transaction.wallet_id.is_not(None),
    ]
    if wallet_ids is not None:
        if not wallet_ids:
            return {}
        conditions.append(Transaction.wallet_id.in_(wallet_ids))

    tx_stmt = (
        select(
            Transaction.wallet_id,
            Transaction.type,
            func.coalesce(func.sum(Transaction.amount), 0),
        )
        .where(*conditions)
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
    return net_map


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

    for field_name, value in updates.items():
        setattr(wallet, field_name, value)

    db.add(wallet)
    try:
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
