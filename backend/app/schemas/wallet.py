"""Định nghĩa dữ liệu tạo mới, cập nhật, chuyển tiền và phản hồi cho Wallet (UC-24 -> UC-28)."""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

WalletType = Literal["cash", "bank", "ewallet", "credit", "other"]


def _validate_wallet_name(value: str) -> str:
    """Chuẩn hóa và kiểm tra tên ví (1–100 ký tự sau khi cắt khoảng trắng)."""
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("Tên ví không được để trống")
    if len(cleaned) > 100:
        raise ValueError("Tên ví tối đa 100 ký tự")
    return cleaned


def _normalize_optional_str(value: str | None) -> str | None:
    """Chuẩn hóa chuỗi tùy chọn (icon, color): cắt khoảng trắng, chuỗi rỗng thành None."""
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned if cleaned else None


class WalletCreate(BaseModel):
    """Schema nhận dữ liệu tạo ví mới từ client (UC-24)."""

    name: str = Field(..., min_length=1, max_length=100)
    type: WalletType
    initial_balance: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0"),
        lt=Decimal("10000000000000"),
        max_digits=15,
        decimal_places=2,
    )
    icon: str | None = Field(default=None, max_length=50)
    color: str | None = Field(default=None, max_length=20)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _validate_wallet_name(value)

    @field_validator("icon", "color")
    @classmethod
    def normalize_optional_fields(cls, value: str | None) -> str | None:
        return _normalize_optional_str(value)


class WalletUpdate(BaseModel):
    """Schema nhận dữ liệu cập nhật ví (tùy chọn từng trường, UC-26)."""

    name: str | None = Field(default=None, min_length=1, max_length=100)
    type: WalletType | None = None
    initial_balance: Decimal | None = Field(
        default=None,
        ge=Decimal("0"),
        lt=Decimal("10000000000000"),
        max_digits=15,
        decimal_places=2,
    )
    icon: str | None = Field(default=None, max_length=50)
    color: str | None = Field(default=None, max_length=20)
    is_archived: bool | None = None

    model_config = ConfigDict(extra="forbid")

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("Tên ví không được là null")
        return _validate_wallet_name(value)

    @field_validator("icon", "color")
    @classmethod
    def normalize_optional_fields(cls, value: str | None) -> str | None:
        return _normalize_optional_str(value)

    @model_validator(mode="after")
    def validate_fields(self) -> "WalletUpdate":
        if not self.model_fields_set:
            raise ValueError("Phải gửi ít nhất một trường để cập nhật")
        for required_if_set in ("name", "type", "initial_balance", "is_archived"):
            if required_if_set in self.model_fields_set and getattr(self, required_if_set) is None:
                raise ValueError(f"Trường '{required_if_set}' không được là null")
        return self


class WalletResponse(BaseModel):
    """Schema phản hồi thông tin ví (không chứa user_id)."""

    id: int
    name: str
    type: WalletType
    initial_balance: Decimal
    current_balance: Decimal
    icon: str | None
    color: str | None
    is_archived: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class WalletListResponse(BaseModel):
    """Schema phản hồi danh sách ví kèm tổng số dư ròng các ví đang hoạt động (UC-25)."""

    total_balance: Decimal
    items: list[WalletResponse]


class WalletTransferCreate(BaseModel):
    """Schema nhận dữ liệu chuyển tiền nội bộ giữa 2 ví của cùng người dùng (UC-28)."""

    from_wallet_id: int = Field(..., gt=0)
    to_wallet_id: int = Field(..., gt=0)
    amount: Decimal = Field(
        ...,
        gt=Decimal("0"),
        lt=Decimal("10000000000000"),
        max_digits=15,
        decimal_places=2,
    )
    description: str | None = None
    transfer_date: date

    @field_validator("description")
    @classmethod
    def normalize_description(cls, value: str | None) -> str | None:
        return _normalize_optional_str(value)


class WalletTransferResponse(BaseModel):
    """Schema phản hồi thông tin giao dịch chuyển ví nội bộ (không chứa user_id)."""

    id: int
    from_wallet_id: int
    to_wallet_id: int
    amount: Decimal
    description: str | None
    transfer_date: date
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class WalletTransferListResponse(BaseModel):
    """Schema phản hồi danh sách lịch sử chuyển tiền giữa các ví có phân trang (UC-28)."""

    items: list[WalletTransferResponse]
    total: int
    page: int
    page_size: int
