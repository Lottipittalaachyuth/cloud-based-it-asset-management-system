from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import func, select

from app.api.auth import Database, current_user, inventory_manager
from app.models.asset import Asset
from app.models.inventory import AssetAssignment, AuditEvent, MaintenanceRecord, Reconciliation
from app.models.user import User
from app.services.inventory import InventoryService
from app.services.storage import archive_reconciliation

router = APIRouter(tags=["Inventory operations"])
Manager = Annotated[User, Depends(inventory_manager)]
Account = Annotated[User, Depends(current_user)]


class AssignAsset(BaseModel):
    assignee_id: UUID


class StartMaintenance(BaseModel):
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class ScanInventory(BaseModel):
    location: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
    observed_tags: Annotated[
        list[Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, min_length=1, max_length=50)]],
        Field(max_length=5000),
    ]


class Record(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID


class AssignmentView(Record):
    asset_id: UUID
    assignee_id: UUID
    assigned_at: datetime
    returned_at: datetime | None


class MaintenanceView(Record):
    asset_id: UUID
    description: str
    started_at: datetime
    completed_at: datetime | None


class ReconciliationView(Record):
    location: str
    matched: list[str]
    missing: list[str]
    unexpected: list[str]
    created_at: datetime


class AuditView(Record):
    actor_id: UUID
    action: str
    resource_id: UUID
    created_at: datetime


@router.post("/assets/{asset_id}/assignments", status_code=201, response_model=AssignmentView)
def assign(asset_id: UUID, payload: AssignAsset, db: Database, actor: Manager):
    return InventoryService(db, actor.id).assign(asset_id, payload.assignee_id)


@router.post("/assets/{asset_id}/return", response_model=AssignmentView)
def return_asset(asset_id: UUID, db: Database, actor: Manager):
    return InventoryService(db, actor.id).return_asset(asset_id)


@router.get("/assignments/me", response_model=list[AssignmentView])
def my_assignments(db: Database, actor: Account, offset: Annotated[int, Query(ge=0)] = 0):
    return db.scalars(select(AssetAssignment).where(AssetAssignment.assignee_id == actor.id)
        .order_by(AssetAssignment.assigned_at.desc(), AssetAssignment.id).offset(offset).limit(100)).all()


@router.post("/assets/{asset_id}/maintenance", status_code=201, response_model=MaintenanceView)
def start_maintenance(asset_id: UUID, payload: StartMaintenance, db: Database, actor: Manager):
    return InventoryService(db, actor.id).start_maintenance(asset_id, payload.description)


@router.post("/assets/{asset_id}/maintenance/complete", response_model=MaintenanceView)
def finish_maintenance(asset_id: UUID, db: Database, actor: Manager):
    return InventoryService(db, actor.id).complete_maintenance(asset_id)


@router.post("/inventory/reconciliations", status_code=201, response_model=ReconciliationView)
def reconcile(payload: ScanInventory, db: Database, actor: Manager):
    return InventoryService(db, actor.id).reconcile(payload.location, set(payload.observed_tags))


@router.get("/audit-events", response_model=list[AuditView])
def audit_events(
    db: Database,
    actor: Account,
    resource_id: UUID | None = None,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    if actor.role != "admin":
        raise HTTPException(403, "Administrator access required")
    statement = select(AuditEvent)
    if resource_id is not None:
        statement = statement.where(AuditEvent.resource_id == resource_id)
    return db.scalars(statement.order_by(AuditEvent.created_at.desc(), AuditEvent.id)
        .offset(offset).limit(100)).all()


class AssigneeView(Record):
    full_name: str
    email: str


@router.get("/inventory/assignees", response_model=list[AssigneeView])
def assignees(db: Database, actor: Manager, search: Annotated[str, Query(min_length=2, max_length=120)]):
    return db.scalars(
        select(User)
        .where(User.is_active, User.email.icontains(search, autoescape=True))
        .order_by(User.email)
        .limit(20)
    ).all()


@router.get("/inventory/summary", response_model=dict[str, int])
def summary(db: Database, actor: Manager):
    counts = dict(db.execute(select(Asset.status, func.count()).where(
        Asset.archived_at.is_(None)
    ).group_by(Asset.status)).all())
    return {
        "total": sum(counts.values()),
        **{status: counts.get(status, 0) for status in ("available", "assigned", "maintenance")},
    }


class ArchiveDownload(BaseModel):
    url: str
    expires_in: int = 300


@router.post("/inventory/reconciliations/{record_id}/archive", response_model=ArchiveDownload)
def archive_scan(record_id: UUID, db: Database, actor: Manager, response: Response):
    record = db.get(Reconciliation, record_id)
    if record is None:
        raise HTTPException(404, "Reconciliation not found")
    payload = ReconciliationView.model_validate(record).model_dump_json().encode()
    url = archive_reconciliation(record, payload)
    response.headers["Cache-Control"] = "no-store"
    return ArchiveDownload(url=url)
