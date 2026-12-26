"""API quản lý ngân sách chi tiêu hằng tháng của người dùng (UC-29 -> UC-32)."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.budget import (
    BudgetCreate,
    BudgetResponse,
    BudgetUpdate,
    MonthlyBudgetListResponse,
)
from app.services.budget_service import (
    BudgetAlreadyExistsError,
    BudgetCategoryNotFoundError,
    BudgetCategoryTypeError,
    create_budget,
    delete_budget,
    get_budget_by_id,
    get_monthly_budgets,
    update_budget,
)

router = APIRouter(prefix="/budgets", tags=["Budgets"])


@router.get(
    "",
    response_model=MonthlyBudgetListResponse,
    status_code=status.HTTP_200_OK,
    summary="Xem danh sách ngân sách tháng kèm tiến độ và cảnh báo (UC-30)",
)
def list_user_monthly_budgets(
    year: int | None = Query(default=None, ge=1900, le=2100),
    month: int | None = Query(default=None, ge=1, le=12),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MonthlyBudgetListResponse:
    """Lấy danh sách ngân sách của tháng (mặc định là tháng/năm hiện tại nếu không truyền)."""
    today = date.today()
    resolved_year = year if year is not None else today.year
    resolved_month = month if month is not None else today.month
    return get_monthly_budgets(
        db,
        current_user,
        year=resolved_year,
        month=resolved_month,
    )


@router.get(
    "/{budget_id}",
    response_model=BudgetResponse,
    status_code=status.HTTP_200_OK,
    summary="Xem chi tiết một ngân sách và tiến độ chi tiêu (UC-30)",
)
def read_user_budget(
    budget_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BudgetResponse:
    """Xem thông tin chi tiết một ngân sách thuộc về người dùng đang đăng nhập."""
    budget = get_budget_by_id(db, current_user, budget_id)
    if budget is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy ngân sách",
        )
    return budget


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


@router.patch(
    "/{budget_id}",
    response_model=BudgetResponse,
    status_code=status.HTTP_200_OK,
    summary="Điều chỉnh hạn mức ngân sách tháng (UC-31)",
)
def update_user_budget(
    budget_id: int,
    data: BudgetUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BudgetResponse:
    """Cập nhật hạn mức tiền của một ngân sách thuộc về người dùng đang đăng nhập."""
    budget = update_budget(db, current_user, budget_id, data)
    if budget is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy ngân sách",
        )
    return budget


@router.delete(
    "/{budget_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Xóa thiết lập ngân sách tháng (UC-32)",
)
def delete_user_budget(
    budget_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Xóa vĩnh viễn một thiết lập ngân sách mà không ảnh hưởng đến giao dịch hay danh mục gốc."""
    deleted = delete_budget(db, current_user, budget_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy ngân sách",
        )
    return None
