from datetime import date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Asset(Base):
    __tablename__ = "assets"

    __table_args__ = (
        CheckConstraint(
            "status IN ('available', 'assigned', "
            "'maintenance', 'retired')",
            name="ck_assets_status",
        ),
        CheckConstraint(
            "purchase_cost >= 0",
            name="ck_assets_purchase_cost",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        primary_key=True, default=uuid4
    )

    asset_tag: Mapped[str] = mapped_column(
        String(50), unique=True, nullable=False
    )

    name: Mapped[str] = mapped_column(
        String(150), nullable=False
    )

    description: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    category_id: Mapped[UUID] = mapped_column(
        ForeignKey("asset_categories.id"),
        nullable=False,
        index=True,
    )

    serial_number: Mapped[str | None] = mapped_column(
        String(100), nullable=True
    )

    manufacturer: Mapped[str | None] = mapped_column(
        String(100), nullable=True
    )

    model: Mapped[str | None] = mapped_column(
        String(100), nullable=True
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="available",
        server_default="available",
        nullable=False,
        index=True,
    )

    location: Mapped[str | None] = mapped_column(
        String(150), nullable=True
    )

    purchase_date: Mapped[date | None] = mapped_column(
        Date, nullable=True
    )

    purchase_cost: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 2), nullable=True
    )

    warranty_expiry: Mapped[date | None] = mapped_column(
        Date, nullable=True
    )

    archived_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
