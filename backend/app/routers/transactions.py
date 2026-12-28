"""API quản lý giao dịch thu chi của người dùng."""

from datetime import date
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.transaction import (
    TransactionCreate,
    TransactionListResponse,
    TransactionResponse,
    TransactionUpdate,
)
from app.services.transaction_service import (
    TransactionCategoryNotFoundError,
    TransactionCategoryTypeMismatchError,
    TransactionNotFoundError,
    TransactionWalletNotFoundError,
    create_transaction,
    delete_transaction,
    export_transactions_csv,
    get_transaction_by_id,
    get_transactions,
    update_transaction,
)
from app.services.wallet_service import InsufficientWalletBalanceError

router = APIRouter(prefix="/transactions", tags=["Transactions"])


def _validate_filter_ranges(
    date_from: date | None,
    date_to: date | None,
    min_amount: Decimal | None,
    max_amount: Decimal | None,
) -> None:
    """Kiểm tra tính hợp lệ của khoảng ngày và khoảng số tiền khi lọc/xuất giao dịch."""
    if date_from is not None and date_to is not None and date_from > date_to:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="date_from không được lớn hơn date_to",
        )
    if min_amount is not None and max_amount is not None and min_amount > max_amount:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="min_amount không được lớn hơn max_amount",
        )


@router.get(
    "",
    response_model=TransactionListResponse,
    status_code=status.HTTP_200_OK,
    summary="Lấy, tìm kiếm và lọc danh sách giao dịch có phân trang (UC-12 / UC-16)",
)
def list_user_transactions(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    order: Literal["asc", "desc"] = Query(default="desc"),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    type: Literal["income", "expense"] | None = Query(default=None),
    category_id: int | None = Query(default=None),
    wallet_id: int | None = Query(default=None),
    min_amount: Decimal | None = Query(default=None, ge=Decimal("0")),
    max_amount: Decimal | None = Query(default=None, ge=Decimal("0")),
    keyword: str | None = Query(default=None, max_length=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TransactionListResponse:
    """Lấy, tìm kiếm và lọc danh sách giao dịch thuộc về người dùng đang đăng nhập kèm phân trang."""
    _validate_filter_ranges(date_from, date_to, min_amount, max_amount)

    items, total = get_transactions(
        db,
        current_user,
        page=page,
        page_size=page_size,
        order=order,
        date_from=date_from,
        date_to=date_to,
        tx_type=type,
        category_id=category_id,
        wallet_id=wallet_id,
        min_amount=min_amount,
        max_amount=max_amount,
        keyword=keyword,
    )
    return TransactionListResponse(
        items=[TransactionResponse.model_validate(tx) for tx in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/export",
    status_code=status.HTTP_200_OK,
    summary="Xuất danh sách giao dịch ra file CSV (UC-37)",
    response_class=StreamingResponse,
)
def export_user_transactions_csv(
    order: Literal["asc", "desc"] = Query(default="desc"),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    type: Literal["income", "expense"] | None = Query(default=None),
    category_id: int | None = Query(default=None),
    wallet_id: int | None = Query(default=None),
    min_amount: Decimal | None = Query(default=None, ge=Decimal("0")),
    max_amount: Decimal | None = Query(default=None, ge=Decimal("0")),
    keyword: str | None = Query(default=None, max_length=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Xuất toàn bộ giao dịch thỏa bộ lọc của người dùng hiện tại ra file CSV chuẩn UTF-8 BOM."""
    _validate_filter_ranges(date_from, date_to, min_amount, max_amount)

    csv_text = export_transactions_csv(
        db,
        current_user,
        order=order,
        date_from=date_from,
        date_to=date_to,
        tx_type=type,
        category_id=category_id,
        wallet_id=wallet_id,
        min_amount=min_amount,
        max_amount=max_amount,
        keyword=keyword,
    )

    if date_from and date_to:
        filename = f"transactions_{date_from.isoformat()}_to_{date_to.isoformat()}.csv"
    elif date_from:
        filename = f"transactions_from_{date_from.isoformat()}.csv"
    elif date_to:
        filename = f"transactions_until_{date_to.isoformat()}.csv"
    else:
        filename = f"transactions_{date.today().isoformat()}.csv"

    csv_bytes = csv_text.encode("utf-8-sig")
    return StreamingResponse(
        iter([csv_bytes]),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
        },
    )


@router.get(
    "/{transaction_id}",
    response_model=TransactionResponse,
    status_code=status.HTTP_200_OK,
    summary="Xem chi tiết giao dịch thu/chi (UC-13)",
)
def read_user_transaction(
    transaction_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TransactionResponse:
    """Xem thông tin chi tiết một giao dịch thuộc về người dùng đang đăng nhập."""
    transaction = get_transaction_by_id(db, current_user, transaction_id)
    if transaction is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy giao dịch",
        )
    return TransactionResponse.model_validate(transaction)


@router.post(
    "",
    response_model=TransactionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Tạo giao dịch thu/chi mới (UC-11)",
)
def create_user_transaction(
    data: TransactionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TransactionResponse:
    """Tạo giao dịch mới thuộc về người dùng đang đăng nhập."""
    try:
        transaction = create_transaction(db, current_user, data)
    except (TransactionCategoryNotFoundError, TransactionWalletNotFoundError) as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except (
        TransactionCategoryTypeMismatchError,
        InsufficientWalletBalanceError,
    ) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    return TransactionResponse.model_validate(transaction)


@router.patch(
    "/{transaction_id}",
    response_model=TransactionResponse,
    status_code=status.HTTP_200_OK,
    summary="Cập nhật giao dịch thu/chi (UC-14)",
)
def update_user_transaction(
    transaction_id: int,
    data: TransactionUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TransactionResponse:
    """Cập nhật một hoặc nhiều trường của giao dịch thuộc về người dùng đang đăng nhập."""
    try:
        transaction = update_transaction(db, current_user, transaction_id, data)
    except (
        TransactionNotFoundError,
        TransactionCategoryNotFoundError,
        TransactionWalletNotFoundError,
    ) as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except (
        TransactionCategoryTypeMismatchError,
        InsufficientWalletBalanceError,
    ) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    return TransactionResponse.model_validate(transaction)


@router.delete(
    "/{transaction_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Xóa giao dịch thu/chi (UC-15)",
)
def delete_user_transaction(
    transaction_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Xóa vĩnh viễn giao dịch thuộc về người dùng đang đăng nhập."""
    try:
        delete_transaction(db, current_user, transaction_id)
    except InsufficientWalletBalanceError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except TransactionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    return None
