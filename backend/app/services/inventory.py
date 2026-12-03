from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.asset import Asset
from app.models.inventory import AssetAssignment, AuditEvent, MaintenanceRecord, Reconciliation
from app.models.notification import Notification
from app.models.user import User
from app.services.asset import AssetService


class InventoryService:
    def __init__(self, db: Session, actor_id: UUID):
        self.db = db
        self.actor_id = actor_id
        self.assets = AssetService(db, actor_id=actor_id)

    def available(self, asset_id: UUID) -> Asset:
        asset = self.assets.get(asset_id, for_update=True)
        if asset.status != "available":
            raise ConflictError("Asset is unavailable")
        return asset

    def assign(self, asset_id: UUID, assignee_id: UUID) -> AssetAssignment:
        asset = self.available(asset_id)
        assignee = self.db.get(User, assignee_id, with_for_update=True)
        if assignee is None or not assignee.is_active:
            raise NotFoundError("Active assignee not found")
        record = AssetAssignment(asset_id=asset.id, assignee_id=assignee.id)
        asset.status = "assigned"
        self.db.add(record)
        self.assets.record("asset.assigned", asset.id)
        self.db.add(Notification(recipient_id=assignee.id, asset_id=asset.id, kind="asset.assigned"))
        self.db.commit()
        return record

    def return_asset(self, asset_id: UUID) -> AssetAssignment:
        asset = self.assets.get(asset_id, for_update=True)
        record = self.db.scalar(select(AssetAssignment).where(
            AssetAssignment.asset_id == asset.id, AssetAssignment.returned_at.is_(None)
        ))
        if record is None:
            raise ConflictError("Asset has no active assignment")
        record.returned_at = datetime.now(timezone.utc)
        asset.status = "available"
        self.assets.record("asset.returned", asset.id)
        self.db.add(Notification(
            recipient_id=record.assignee_id, asset_id=asset.id, kind="asset.returned"
        ))
        self.db.commit()
        return record

    def start_maintenance(self, asset_id: UUID, description: str) -> MaintenanceRecord:
        asset = self.available(asset_id)
        record = MaintenanceRecord(asset_id=asset.id, description=description)
        asset.status = "maintenance"
        self.db.add(record)
        self.assets.record("maintenance.started", asset.id)
        self.db.commit()
        return record

    def complete_maintenance(self, asset_id: UUID) -> MaintenanceRecord:
        asset = self.assets.get(asset_id, for_update=True)
        record = self.db.scalar(select(MaintenanceRecord).where(
            MaintenanceRecord.asset_id == asset.id, MaintenanceRecord.completed_at.is_(None)
        ))
        if record is None:
            raise ConflictError("Asset has no open maintenance record")
        record.completed_at = datetime.now(timezone.utc)
        asset.status = "available"
        self.assets.record("maintenance.completed", asset.id)
        self.db.commit()
        return record

    def reconcile(self, location: str, scanned_tags: set[str]) -> Reconciliation:
        expected = set(self.db.scalars(select(Asset.asset_tag).where(
            Asset.archived_at.is_(None), func.lower(Asset.location) == location.lower()
        )))
        record = Reconciliation(
            location=location,
            actor_id=self.actor_id,
            matched=sorted(expected & scanned_tags),
            missing=sorted(expected - scanned_tags),
            unexpected=sorted(scanned_tags - expected),
        )
        self.db.add(record)
        self.db.flush()
        self.db.add(AuditEvent(
            actor_id=self.actor_id, action="inventory.reconciled", resource_id=record.id
        ))
        self.db.commit()
        return record
