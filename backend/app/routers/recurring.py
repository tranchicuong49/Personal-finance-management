"""API quản lý giao dịch định kỳ tự động của người dùng (UC-33)."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.recurring import RecurringCreate, RecurringResponse
from app.services.recurring_service import (
    RecurringCategoryNotFoundError,
    RecurringCategoryTypeMismatchError,
    RecurringInvalidDateRangeError,
    RecurringWalletNotFoundError,
    create_recurring_rule,
)

router = APIRouter(prefix="/recurring", tags=["Recurring Transactions"])


@router.post(
    "",
    response_model=RecurringResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Thiết lập mẫu giao dịch định kỳ mới (UC-33)",
)
def create_user_recurring_rule(
    data: RecurringCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RecurringResponse:
    """Tạo lịch giao dịch thu/chi lặp lại định kỳ thuộc về người dùng đang đăng nhập."""
    try:
        rule = create_recurring_rule(db, current_user, data)
    except (
        RecurringInvalidDateRangeError,
        RecurringCategoryTypeMismatchError,
    ) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except (RecurringCategoryNotFoundError, RecurringWalletNotFoundError) as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    return RecurringResponse.model_validate(rule)
