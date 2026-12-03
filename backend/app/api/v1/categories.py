from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.auth import inventory_manager
from app.db.session import get_db
from app.schemas.category import (
    CategoryCreate,
    CategoryResponse,
)
from app.services.category import CategoryService


router = APIRouter(
    prefix="/categories",
    tags=["Categories"],
)

DatabaseSession = Annotated[
    Session,
    Depends(get_db),
]


@router.post(
    "",
    dependencies=[Depends(inventory_manager)],
    response_model=CategoryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new asset category",
)
def create_category(
    payload: CategoryCreate,
    db: DatabaseSession,
):
    service = CategoryService(db)

    return service.create(
        name=payload.name,
        description=payload.description,
    )


@router.get(
    "",
    response_model=list[CategoryResponse],
    status_code=status.HTTP_200_OK,
    summary="List all asset categories",
)
def list_categories(db: DatabaseSession):
    service = CategoryService(db)

    return service.list_all()
