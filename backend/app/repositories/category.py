from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.category import AssetCategory


class CategoryRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, category_id: UUID):
        return self.db.get(AssetCategory, category_id)

    def get_by_name(self, name: str):
        statement = select(AssetCategory).where(
            AssetCategory.name == name
        )
        return self.db.scalar(statement)

    def list_all(self):
        statement = select(AssetCategory).order_by(
            AssetCategory.name
        )
        return list(self.db.scalars(statement).all())

    def create(self, name: str, description: str | None = None):
        category = AssetCategory(
            name=name,
            description=description,
        )
        self.db.add(category)
        self.db.flush()
        return category
