"""API quản lý giao dịch thu chi của người dùng."""

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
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
    create_transaction,
    delete_transaction,
    get_transaction_by_id,
    get_transactions,
    update_transaction,
)

router = APIRouter(prefix="/transactions", tags=["Transactions"])


@router.get(
    "",
    response_model=TransactionListResponse,
    status_code=status.HTTP_200_OK,
    summary="Lấy và lọc danh sách giao dịch có phân trang (UC-12 / UC-16)",
)
def list_user_transactions(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    order: Literal["asc", "desc"] = Query(default="desc"),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    type: Literal["income", "expense"] | None = Query(default=None),
    category_id: int | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TransactionListResponse:
    """Lấy và lọc danh sách giao dịch thuộc về người dùng đang đăng nhập kèm phân trang."""
    if date_from is not None and date_to is not None and date_from > date_to:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="date_from không được lớn hơn date_to",
        )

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
    )
    return TransactionListResponse(
        items=[TransactionResponse.model_validate(tx) for tx in items],
        total=total,
        page=page,
        page_size=page_size,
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
    except TransactionCategoryNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except TransactionCategoryTypeMismatchError as exc:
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
    except (TransactionNotFoundError, TransactionCategoryNotFoundError) as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except TransactionCategoryTypeMismatchError as exc:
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
    except TransactionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    return None
