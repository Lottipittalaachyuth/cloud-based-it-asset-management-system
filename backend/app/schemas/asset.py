from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


class AssetDetails(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    description: str | None = Field(
        default=None, max_length=5000
    )
    serial_number: str | None = Field(
        default=None, max_length=100
    )
    manufacturer: str | None = Field(
        default=None, max_length=100
    )
    model: str | None = Field(
        default=None, max_length=100
    )
    location: str | None = Field(
        default=None, max_length=150
    )
    purchase_date: date | None = None
    purchase_cost: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=12,
        decimal_places=2,
        allow_inf_nan=False,
    )
    warranty_expiry: date | None = None


class AssetCreate(AssetDetails):
    asset_tag: str = Field(
        min_length=1,
        max_length=50,
        examples=["IT-LAP-001"],
    )
    name: str = Field(
        min_length=1,
        max_length=150,
        examples=["Dell Latitude Laptop"],
    )
    category_id: UUID

    @field_validator("asset_tag", mode="before")
    @classmethod
    def normalize_asset_tag(cls, value):
        if isinstance(value, str):
            return value.strip().upper()
        return value


class AssetUpdate(AssetDetails):
    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=150,
    )
    category_id: UUID | None = None

    @model_validator(mode="after")
    def validate_update(self):
        if not self.model_fields_set:
            raise ValueError("At least one field is required")

        for field in ("name", "category_id"):
            if (
                field in self.model_fields_set
                and getattr(self, field) is None
            ):
                raise ValueError(f"{field} cannot be null")

        return self


class AssetResponse(AssetDetails):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    asset_tag: str
    name: str
    category_id: UUID

    status: Literal[
        "available",
        "assigned",
        "maintenance",
        "retired",
    ]

    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime
