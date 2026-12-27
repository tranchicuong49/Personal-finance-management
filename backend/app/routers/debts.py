"""API quản lý Sổ nợ cá nhân - Đi vay & Cho vay (UC-39)."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.debt import DebtCreate, DebtResponse
from app.services.debt_service import (
    DebtInvalidDateRangeError,
    DebtWalletNotFoundError,
    create_debt,
)

router = APIRouter(prefix="/debts", tags=["Debts"])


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
    except DebtInvalidDateRangeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except DebtWalletNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
