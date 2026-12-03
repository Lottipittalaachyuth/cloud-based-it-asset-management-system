from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AssetAssignment(Base):
    __tablename__ = "asset_assignments"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    asset_id: Mapped[UUID] = mapped_column(ForeignKey("assets.id"), index=True)
    assignee_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    returned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class MaintenanceRecord(Base):
    __tablename__ = "maintenance_records"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    asset_id: Mapped[UUID] = mapped_column(ForeignKey("assets.id"), index=True)
    description: Mapped[str] = mapped_column(Text)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Reconciliation(Base):
    __tablename__ = "inventory_reconciliations"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    location: Mapped[str] = mapped_column(String(150))
    actor_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    missing: Mapped[list[str]] = mapped_column(JSONB)
    unexpected: Mapped[list[str]] = mapped_column(JSONB)
    matched: Mapped[list[str]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    actor_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    action: Mapped[str] = mapped_column(String(80))
    resource_id: Mapped[UUID] = mapped_column(index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


Index(
    "uq_asset_assignment_active",
    AssetAssignment.asset_id,
    unique=True,
    postgresql_where=AssetAssignment.returned_at.is_(None),
)
Index(
    "uq_asset_maintenance_active",
    MaintenanceRecord.asset_id,
    unique=True,
    postgresql_where=MaintenanceRecord.completed_at.is_(None),
)
