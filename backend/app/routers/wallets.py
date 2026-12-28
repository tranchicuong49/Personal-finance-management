"""API quản lý ví / nguồn tiền và chuyển tiền nội bộ (UC-24 -> UC-28)."""

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.wallet import (
    WalletCreate,
    WalletListResponse,
    WalletResponse,
    WalletTransferCreate,
    WalletTransferListResponse,
    WalletTransferResponse,
    WalletUpdate,
)
from app.services.wallet_service import (
    InsufficientWalletBalanceError,
    SameWalletTransferError,
    WalletAlreadyExistsError,
    WalletInUseError,
    WalletNotFoundError,
    WalletTransferNotFoundError,
    create_wallet,
    create_wallet_transfer,
    delete_wallet,
    delete_wallet_transfer,
    get_wallet_by_id,
    get_wallet_transfers,
    get_wallets,
    update_wallet,
)

router = APIRouter(prefix="/wallets", tags=["Wallets"])


@router.get(
    "",
    response_model=WalletListResponse,
    status_code=status.HTTP_200_OK,
    summary="Lấy danh sách ví kèm số dư thực tế và tổng tài sản (UC-25)",
)
def list_user_wallets(
    include_archived: bool = Query(default=True),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WalletListResponse:
    """Lấy danh sách các ví thuộc người dùng hiện tại kèm số dư từng ví và tổng số dư ví đang hoạt động."""
    return get_wallets(db, current_user, include_archived=include_archived)


@router.post(
    "",
    response_model=WalletResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Tạo ví/nguồn tiền mới (UC-24)",
)
def create_user_wallet(
    data: WalletCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WalletResponse:
    """Tạo ví mới thuộc về người dùng đang đăng nhập."""
    try:
        wallet = create_wallet(db, current_user, data)
    except WalletAlreadyExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    return WalletResponse.model_validate(wallet)


@router.post(
    "/transfers",
    response_model=WalletTransferResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Chuyển tiền nội bộ giữa các ví (UC-28)",
)
def create_user_wallet_transfer(
    data: WalletTransferCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WalletTransferResponse:
    """Chuyển tiền nội bộ từ ví nguồn sang ví đích mà không tính vào thống kê thu/chi."""
    try:
        transfer = create_wallet_transfer(db, current_user, data)
    except (SameWalletTransferError, InsufficientWalletBalanceError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except WalletNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    return WalletTransferResponse.model_validate(transfer)


@router.get(
    "/transfers",
    response_model=WalletTransferListResponse,
    status_code=status.HTTP_200_OK,
    summary="Lấy lịch sử chuyển tiền nội bộ giữa các ví (UC-28)",
)
def list_user_wallet_transfers(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    order: Literal["asc", "desc"] = Query(default="desc"),
    wallet_id: int | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WalletTransferListResponse:
    """Xem danh sách lịch sử chuyển tiền nội bộ có phân trang và lọc theo ví/khoảng ngày."""
    if date_from is not None and date_to is not None and date_from > date_to:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="date_from không được lớn hơn date_to",
        )

    items, total = get_wallet_transfers(
        db,
        current_user,
        page=page,
        page_size=page_size,
        order=order,
        wallet_id=wallet_id,
        date_from=date_from,
        date_to=date_to,
    )
    return WalletTransferListResponse(
        items=[WalletTransferResponse.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.delete(
    "/transfers/{transfer_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Xóa giao dịch chuyển tiền nội bộ (UC-28)",
)
def delete_user_wallet_transfer(
    transfer_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Xóa giao dịch chuyển ví nhập nhầm và hoàn lại số dư động cho hai ví liên quan."""
    try:
        delete_wallet_transfer(db, current_user, transfer_id)
    except InsufficientWalletBalanceError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except WalletTransferNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    return None


@router.get(
    "/{wallet_id}",
    response_model=WalletResponse,
    status_code=status.HTTP_200_OK,
    summary="Xem chi tiết ví và số dư thực tế (UC-25)",
)
def read_user_wallet(
    wallet_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WalletResponse:
    """Xem thông tin chi tiết một ví kèm số dư hiện tại thuộc về người dùng đang đăng nhập."""
    wallet = get_wallet_by_id(db, current_user, wallet_id)
    if wallet is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy ví",
        )
    return WalletResponse.model_validate(wallet)


@router.patch(
    "/{wallet_id}",
    response_model=WalletResponse,
    status_code=status.HTTP_200_OK,
    summary="Cập nhật thông tin ví (UC-26)",
)
def update_user_wallet(
    wallet_id: int,
    data: WalletUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WalletResponse:
    """Cập nhật tên, loại, số dư đầu kỳ, icon/color hoặc trạng thái lưu trữ của ví."""
    try:
        wallet = update_wallet(db, current_user, wallet_id, data)
    except InsufficientWalletBalanceError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except WalletAlreadyExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    if wallet is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy ví",
        )
    return WalletResponse.model_validate(wallet)


@router.delete(
    "/{wallet_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Xóa ví/nguồn tiền (UC-27)",
)
def delete_user_wallet(
    wallet_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Xóa vĩnh viễn ví thuộc về người dùng đang đăng nhập nếu chưa phát sinh giao dịch."""
    try:
        deleted = delete_wallet(db, current_user, wallet_id)
    except WalletInUseError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy ví",
        )
    return None
