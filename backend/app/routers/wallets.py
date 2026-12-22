"""API quản lý ví / nguồn tiền của người dùng."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.wallet import WalletCreate, WalletResponse
from app.services.wallet_service import WalletAlreadyExistsError, create_wallet

router = APIRouter(prefix="/wallets", tags=["Wallets"])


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
