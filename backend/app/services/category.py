from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, ValidationError
from app.repositories.category import CategoryRepository


class CategoryService:
    def __init__(self, db: Session):
        self.db = db
        self.repository = CategoryRepository(db)

    def create(self, name: str, description: str | None = None):
        name = name.strip()

        if not name or len(name) > 100:
            raise ValidationError("Invalid category name")

        try:
            if self.repository.get_by_name(name):
                raise ConflictError("Category already exists")

            category = self.repository.create(name, description)
            self.db.commit()
            return category

        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError(
                "Category conflicts with existing data"
            ) from exc

        except Exception:
            self.db.rollback()
            raise

    def list_all(self):
        return self.repository.list_all()
