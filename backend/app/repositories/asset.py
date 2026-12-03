from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.asset import Asset


class AssetRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, asset_id: UUID, *, for_update: bool = False):
        statement = select(Asset).where(
            Asset.id == asset_id,
            Asset.archived_at.is_(None),
        )
        if for_update:
            statement = statement.with_for_update().execution_options(populate_existing=True)
        return self.db.scalar(statement)

    def get_by_tag(self, asset_tag: str):
        statement = select(Asset).where(
            Asset.asset_tag == asset_tag
        )
        return self.db.scalar(statement)

    def list_all(
        self,
        offset: int = 0,
        limit: int = 20,
        search: str | None = None,
    ):
        statement = select(Asset).where(
            Asset.archived_at.is_(None)
        )

        if search:
            pattern = f"%{search}%"
            statement = statement.where(
                or_(
                    Asset.name.ilike(pattern),
                    Asset.asset_tag.ilike(pattern),
                    Asset.serial_number.ilike(pattern),
                )
            )

        statement = (
            statement
            .order_by(Asset.created_at.desc(), Asset.id)
            .offset(offset)
            .limit(limit)
        )

        return list(self.db.scalars(statement).all())

    def create(self, data: dict):
        asset = Asset(**data)
        self.db.add(asset)
        self.db.flush()
        return asset

    def update(self, asset: Asset, data: dict):
        for key, value in data.items():
            setattr(asset, key, value)

        self.db.flush()
        return asset

    def archive(self, asset: Asset):
        asset.archived_at = datetime.now(timezone.utc)
        asset.status = "retired"
        self.db.flush()
        return asset
