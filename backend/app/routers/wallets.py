"""API quản lý ví / nguồn tiền của người dùng (UC-24 -> UC-27)."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.wallet import (
    WalletCreate,
    WalletListResponse,
    WalletResponse,
    WalletUpdate,
)
from app.services.wallet_service import (
    WalletAlreadyExistsError,
    WalletInUseError,
    create_wallet,
    delete_wallet,
    get_wallet_by_id,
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
