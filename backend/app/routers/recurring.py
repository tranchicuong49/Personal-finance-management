"""API quản lý giao dịch định kỳ tự động của người dùng (UC-33 -> UC-36)."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.recurring import (
    RecurringCreate,
    RecurringFrequency,
    RecurringListResponse,
    RecurringProcessResponse,
    RecurringResponse,
    RecurringUpdate,
)
from app.services.recurring_service import (
    RecurringCategoryNotFoundError,
    RecurringCategoryTypeMismatchError,
    RecurringInvalidDateRangeError,
    RecurringRuleExpiredError,
    RecurringWalletNotFoundError,
    create_recurring_rule,
    delete_recurring_rule,
    get_recurring_rule_by_id,
    get_recurring_rules,
    process_due_recurring_rules,
    toggle_recurring_rule,
    update_recurring_rule,
)
from app.services.wallet_service import InsufficientWalletBalanceError

router = APIRouter(prefix="/recurring", tags=["Recurring Transactions"])


@router.get(
    "",
    response_model=RecurringListResponse,
    status_code=status.HTTP_200_OK,
    summary="Xem danh sách các mẫu giao dịch định kỳ (UC-34)",
)
def list_user_recurring_rules(
    is_active: bool | None = Query(default=None),
    lifecycle_status: Literal["active", "expired", "paused"] | None = Query(
        default=None
    ),
    type: Literal["income", "expense"] | None = Query(default=None),
    frequency: RecurringFrequency | None = Query(default=None),
    due_only: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RecurringListResponse:
    """Lấy danh sách mẫu giao dịch định kỳ thuộc về người dùng đang đăng nhập kèm phân loại vòng đời."""
    return get_recurring_rules(
        db,
        current_user,
        is_active=is_active,
        lifecycle_status=lifecycle_status,
        tx_type=type,
        frequency=frequency,
        due_only=due_only,
    )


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


@router.post(
    "/process",
    response_model=RecurringProcessResponse,
    status_code=status.HTTP_200_OK,
    summary="Thực thi tự động các mẫu giao dịch định kỳ đã đến hạn (UC-36)",
)
def process_user_due_recurring_rules(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RecurringProcessResponse:
    """Quét và sinh giao dịch thực tế cho các lịch định kỳ đang hoạt động có next_run_date <= hôm nay (idempotent)."""
    try:
        return process_due_recurring_rules(db, current_user)
    except InsufficientWalletBalanceError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


@router.post(
    "/{recurring_id}/toggle",
    response_model=RecurringResponse,
    status_code=status.HTTP_200_OK,
    summary="Bật / Tắt nhanh trạng thái hoạt động của mẫu định kỳ (UC-35)",
)
def toggle_user_recurring_rule(
    recurring_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RecurringResponse:
    """Gạt công tắc Tạm dừng <-> Kích hoạt lại mẫu định kỳ (tự động trượt next_run_date nếu bật lại từ quá khứ)."""
    try:
        rule = toggle_recurring_rule(db, current_user, recurring_id)
    except RecurringRuleExpiredError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    if rule is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy mẫu giao dịch định kỳ",
        )
    return RecurringResponse.model_validate(rule)


@router.get(
    "/{recurring_id}",
    response_model=RecurringResponse,
    status_code=status.HTTP_200_OK,
    summary="Xem chi tiết một mẫu giao dịch định kỳ (UC-34)",
)
def read_user_recurring_rule(
    recurring_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RecurringResponse:
    """Xem thông tin chi tiết một mẫu giao dịch định kỳ thuộc về người dùng đang đăng nhập."""
    rule = get_recurring_rule_by_id(db, current_user, recurring_id)
    if rule is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy mẫu giao dịch định kỳ",
        )
    return RecurringResponse.model_validate(rule)


@router.patch(
    "/{recurring_id}",
    response_model=RecurringResponse,
    status_code=status.HTTP_200_OK,
    summary="Cập nhật thông tin hoặc bật/tắt mẫu giao dịch định kỳ (UC-35)",
)
def update_user_recurring_rule(
    recurring_id: int,
    data: RecurringUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RecurringResponse:
    """Chỉnh sửa số tiền, danh mục, ví, chu kỳ, ngày kết thúc hoặc trạng thái của mẫu định kỳ."""
    try:
        rule = update_recurring_rule(db, current_user, recurring_id, data)
    except (
        RecurringInvalidDateRangeError,
        RecurringCategoryTypeMismatchError,
        RecurringRuleExpiredError,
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

    if rule is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy mẫu giao dịch định kỳ",
        )
    return RecurringResponse.model_validate(rule)


@router.delete(
    "/{recurring_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Xóa mẫu giao dịch định kỳ (giữ nguyên giao dịch lịch sử, UC-35)",
)
def delete_user_recurring_rule(
    recurring_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Xóa vĩnh viễn mẫu định kỳ; các giao dịch đã từng sinh ra vẫn được bảo toàn (ON DELETE SET NULL)."""
    deleted = delete_recurring_rule(db, current_user, recurring_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy mẫu giao dịch định kỳ",
        )
    return None
