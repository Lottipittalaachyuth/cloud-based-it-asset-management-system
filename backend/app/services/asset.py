from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import (
    ConflictError,
    NotFoundError,
    ValidationError,
)
from app.repositories.asset import AssetRepository
from app.repositories.category import CategoryRepository


class AssetService:
    CREATE_FIELDS = {
        "asset_tag",
        "name",
        "category_id",
        "description",
        "serial_number",
        "manufacturer",
        "model",
        "location",
        "purchase_date",
        "purchase_cost",
        "warranty_expiry",
    }

    UPDATE_FIELDS = CREATE_FIELDS - {"asset_tag"}

    def __init__(self, db: Session):
        self.db = db
        self.repository = AssetRepository(db)
        self.categories = CategoryRepository(db)

    def get(self, asset_id: UUID):
        asset = self.repository.get_by_id(asset_id)

        if asset is None:
            raise NotFoundError("Asset not found")

        return asset

    def list_all(self, offset=0, limit=20, search=None):
        if offset < 0 or not 1 <= limit <= 100:
            raise ValidationError("Invalid pagination parameters")

        return self.repository.list_all(offset, limit, search)

    def create(self, data: dict):
        data = dict(data)

        if set(data) - self.CREATE_FIELDS:
            raise ValidationError("Unsupported asset fields")

        required = {"asset_tag", "name", "category_id"}

        if not required.issubset(data):
            raise ValidationError("Required asset fields are missing")

        for field, maximum in (("asset_tag", 50), ("name", 150)):
            value = data[field]

            if not isinstance(value, str):
                raise ValidationError(f"Invalid {field}")

            value = value.strip()

            if field == "asset_tag":
                value = value.upper()

            if not value or len(value) > maximum:
                raise ValidationError(f"Invalid {field}")

            data[field] = value

        if not isinstance(data["category_id"], UUID):
            raise ValidationError("Invalid category ID")

        try:
            if self.repository.get_by_tag(data["asset_tag"]):
                raise ConflictError("Asset tag already exists")

            if not self.categories.get_by_id(data["category_id"]):
                raise NotFoundError("Category not found")

            asset = self.repository.create(data)
            self.db.commit()
            return asset

        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError(
                "Asset conflicts with database constraints"
            ) from exc

        except Exception:
            self.db.rollback()
            raise

    def update(self, asset_id: UUID, data: dict):
        data = dict(data)

        if set(data) - self.UPDATE_FIELDS:
            raise ValidationError("Unsupported update fields")

        if "name" in data:
            name = data["name"]

            if not isinstance(name, str) or not name.strip():
                raise ValidationError("Invalid asset name")

            data["name"] = name.strip()

            if len(data["name"]) > 150:
                raise ValidationError("Invalid asset name")

        if "category_id" in data:
            if not isinstance(data["category_id"], UUID):
                raise ValidationError("Invalid category ID")

        try:
            asset = self.get(asset_id)

            if "category_id" in data:
                if not self.categories.get_by_id(data["category_id"]):
                    raise NotFoundError("Category not found")

            asset = self.repository.update(asset, data)
            self.db.commit()
            return asset

        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError(
                "Update conflicts with database constraints"
            ) from exc

        except Exception:
            self.db.rollback()
            raise

    def archive(self, asset_id: UUID):
        try:
            asset = self.get(asset_id)

            if asset.status == "assigned":
                raise ConflictError(
                    "Assigned assets cannot be archived"
                )

            asset = self.repository.archive(asset)
            self.db.commit()
            return asset

        except Exception:
            self.db.rollback()
            raise
