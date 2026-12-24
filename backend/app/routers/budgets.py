"""API quản lý ngân sách chi tiêu hằng tháng của người dùng (UC-29)."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.budget import BudgetCreate, BudgetResponse
from app.services.budget_service import (
    BudgetAlreadyExistsError,
    BudgetCategoryNotFoundError,
    BudgetCategoryTypeError,
    create_budget,
)

router = APIRouter(prefix="/budgets", tags=["Budgets"])


@router.post(
    "",
    response_model=BudgetResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Thiết lập ngân sách chi tiêu tháng (UC-29)",
)
def create_user_budget(
    data: BudgetCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BudgetResponse:
    """Thiết lập hạn mức chi tiêu cho một danh mục chi tiêu trong tháng/năm xác định."""
    try:
        return create_budget(db, current_user, data)
    except BudgetCategoryNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except BudgetCategoryTypeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except BudgetAlreadyExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
