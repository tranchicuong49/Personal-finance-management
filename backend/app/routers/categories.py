"""API quản lý danh mục thu chi của người dùng (UC-06 -> UC-10, BR-23)."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.category import (
    CategoryCreate,
    CategoryResponse,
    CategorySeedResponse,
    CategoryUpdate,
)
from app.services.category_service import (
    CategoryAlreadyExistsError,
    CategoryInUseError,
    CategoryTypeInUseError,
    create_category,
    delete_category,
    get_categories,
    get_category_by_id,
    seed_default_categories_for_user,
    update_category,
)

router = APIRouter(prefix="/categories", tags=["Categories"])


@router.get(
    "",
    response_model=list[CategoryResponse],
    status_code=status.HTTP_200_OK,
    summary="Lấy danh sách danh mục thu/chi (UC-07)",
)
def list_user_categories(
    type: Literal["income", "expense"] | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[CategoryResponse]:
    """Lấy danh sách danh mục thuộc về người dùng đang đăng nhập (tùy chọn lọc theo loại income/expense)."""
    categories = get_categories(db, current_user, category_type=type)
    return [CategoryResponse.model_validate(cat) for cat in categories]


@router.post(
    "/seed-defaults",
    response_model=CategorySeedResponse,
    status_code=status.HTTP_200_OK,
    summary="Khôi phục / bổ sung bộ 15 danh mục mặc định còn thiếu (BR-23)",
)
def restore_user_default_categories(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CategorySeedResponse:
    """Bổ sung các danh mục phổ biến mặc định chưa có trong tài khoản của người dùng (không ghi đè danh mục cũ)."""
    added = seed_default_categories_for_user(db, current_user.id, commit=True)
    all_categories = get_categories(db, current_user)
    return CategorySeedResponse(
        added_count=len(added),
        total_count=len(all_categories),
        items=[CategoryResponse.model_validate(cat) for cat in all_categories],
    )


@router.get(
    "/{category_id}",
    response_model=CategoryResponse,
    status_code=status.HTTP_200_OK,
    summary="Xem chi tiết danh mục thu/chi (UC-08)",
)
def read_user_category(
    category_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CategoryResponse:
    """Xem thông tin chi tiết một danh mục thuộc về người dùng đang đăng nhập."""
    category = get_category_by_id(db, current_user, category_id)
    if category is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy danh mục",
        )
    return CategoryResponse.model_validate(category)


@router.post(
    "",
    response_model=CategoryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Tạo danh mục thu/chi mới (UC-06)",
)
def create_user_category(
    data: CategoryCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CategoryResponse:
    """Tạo danh mục mới thuộc về người dùng đang đăng nhập."""
    try:
        category = create_category(db, current_user, data)
    except CategoryAlreadyExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    return CategoryResponse.model_validate(category)


@router.patch(
    "/{category_id}",
    response_model=CategoryResponse,
    status_code=status.HTTP_200_OK,
    summary="Cập nhật danh mục thu/chi (UC-09)",
)
def update_user_category(
    category_id: int,
    data: CategoryUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CategoryResponse:
    """Cập nhật tên hoặc loại danh mục thuộc về người dùng đang đăng nhập."""
    try:
        category = update_category(db, current_user, category_id, data)
    except (CategoryAlreadyExistsError, CategoryTypeInUseError) as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    if category is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy danh mục",
        )
    return CategoryResponse.model_validate(category)


@router.delete(
    "/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Xóa danh mục thu/chi (UC-10)",
)
def delete_user_category(
    category_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Xóa vĩnh viễn danh mục thuộc về người dùng đang đăng nhập."""
    try:
        deleted = delete_category(db, current_user, category_id)
    except CategoryInUseError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy danh mục",
        )
    return None
