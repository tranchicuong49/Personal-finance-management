"""API quản lý Sổ nợ cá nhân - Đi vay & Cho vay (UC-39..UC-44)."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.debt import (
    DebtCreate,
    DebtDetailResponse,
    DebtListResponse,
    DebtPaymentCreate,
    DebtResponse,
    DebtStatus,
    DebtType,
    DebtUpdate,
)
from app.services.debt_service import (
    DebtInvalidDateRangeError,
    DebtNotFoundError,
    DebtPaymentExceedsRemainingError,
    DebtPrincipalBelowPaidError,
    DebtWalletNotFoundError,
    create_debt,
    delete_debt,
    get_debt_detail,
    get_debts,
    record_debt_payment,
    update_debt,
)
from app.services.wallet_service import InsufficientWalletBalanceError

router = APIRouter(prefix="/debts", tags=["Debts"])


@router.get(
    "",
    response_model=DebtListResponse,
    status_code=status.HTTP_200_OK,
    summary="Xem danh sách Sổ nợ và tổng hợp Phải thu / Phải trả (UC-40)",
)
def list_user_debts(
    type: DebtType | None = Query(default=None),
    status: DebtStatus | None = Query(default=None),
    is_overdue: bool | None = Query(default=None),
    wallet_id: int | None = Query(default=None),
    keyword: str | None = Query(default=None, max_length=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DebtListResponse:
    """Lấy danh sách các khoản Đi vay / Cho vay kèm tổng hợp dư nợ còn phải thu, phải trả và công nợ ròng."""
    return get_debts(
        db,
        current_user,
        debt_type=type,
        status_filter=status,
        is_overdue=is_overdue,
        wallet_id=wallet_id,
        keyword=keyword,
    )


@router.post(
    "",
    response_model=DebtResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Ghi nhận khoản Đi vay / Cho vay mới (UC-39)",
)
def create_user_debt(
    data: DebtCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DebtResponse:
    """Tạo bản ghi khoản nợ mới thuộc về người dùng đang đăng nhập và đồng bộ số dư ví (nếu chọn ví)."""
    try:
        return create_debt(db, current_user, data)
    except (DebtInvalidDateRangeError, InsufficientWalletBalanceError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except DebtWalletNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.get(
    "/{debt_id}",
    response_model=DebtDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Xem chi tiết khoản nợ và lịch sử thanh toán từng đợt (UC-41)",
)
def read_user_debt_detail(
    debt_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DebtDetailResponse:
    """Lấy thông tin chi tiết một khoản nợ kèm tiến độ thanh toán và danh sách các đợt trả góp."""
    try:
        return get_debt_detail(db, current_user, debt_id)
    except DebtNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.patch(
    "/{debt_id}",
    response_model=DebtResponse,
    status_code=status.HTTP_200_OK,
    summary="Cập nhật thông tin khoản nợ (UC-42)",
)
def update_user_debt(
    debt_id: int,
    data: DebtUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DebtResponse:
    """Chỉnh sửa thông tin khoản nợ, kiểm tra gốc không thấp hơn số tiền đã trả và tự động đồng bộ trạng thái tất toán."""
    try:
        return update_debt(db, current_user, debt_id, data)
    except (
        DebtInvalidDateRangeError,
        DebtPrincipalBelowPaidError,
        InsufficientWalletBalanceError,
    ) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except (DebtNotFoundError, DebtWalletNotFoundError) as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.delete(
    "/{debt_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Xóa khoản nợ bị nhập nhầm kèm lịch sử thanh toán (UC-44)",
)
def delete_user_debt(
    debt_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Xóa vĩnh viễn khoản nợ và tự động xóa lan truyền (ON DELETE CASCADE) toàn bộ các đợt thanh toán con, khôi phục số dư ví liên kết."""
    try:
        delete_debt(db, current_user, debt_id)
    except InsufficientWalletBalanceError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except DebtNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    return None


@router.post(
    "/{debt_id}/payments",
    response_model=DebtDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Ghi nhận một đợt trả nợ / thu hồi nợ (UC-43)",
)
def create_user_debt_payment(
    debt_id: int,
    data: DebtPaymentCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DebtDetailResponse:
    """Ghi nhận một đợt thanh toán vào sổ nợ, đồng bộ số dư ví liên kết và tự động chuyển trạng thái settled khi trả đủ 100%."""
    try:
        return record_debt_payment(db, current_user, debt_id, data)
    except (
        DebtPaymentExceedsRemainingError,
        InsufficientWalletBalanceError,
    ) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except (DebtNotFoundError, DebtWalletNotFoundError) as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
