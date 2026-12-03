from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    Query,
    Response,
    status,
)
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.asset import (
    AssetCreate,
    AssetUpdate,
    AssetResponse,
)
from app.services.asset import AssetService


router = APIRouter(
    prefix="/assets",
    tags=["Assets"],
)

DatabaseSession = Annotated[
    Session,
    Depends(get_db),
]


@router.post(
    "",
    response_model=AssetResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new IT asset",
)
def create_asset(
    payload: AssetCreate,
    db: DatabaseSession,
):
    service = AssetService(db)

    return service.create(payload.model_dump())


@router.get(
    "",
    response_model=list[AssetResponse],
    summary="List and search IT assets",
)
def list_assets(
    db: DatabaseSession,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    search: Annotated[
        str | None,
        Query(max_length=150),
    ] = None,
):
    service = AssetService(db)

    return service.list_all(
        offset=offset,
        limit=limit,
        search=search,
    )


@router.get(
    "/{asset_id}",
    response_model=AssetResponse,
    summary="Retrieve an IT asset",
)
def get_asset(
    asset_id: UUID,
    db: DatabaseSession,
):
    service = AssetService(db)

    return service.get(asset_id)


@router.patch(
    "/{asset_id}",
    response_model=AssetResponse,
    summary="Partially update an IT asset",
)
def update_asset(
    asset_id: UUID,
    payload: AssetUpdate,
    db: DatabaseSession,
):
    service = AssetService(db)

    return service.update(
        asset_id,
        payload.model_dump(exclude_unset=True),
    )


@router.delete(
    "/{asset_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Archive an IT asset",
)
def archive_asset(
    asset_id: UUID,
    db: DatabaseSession,
):
    service = AssetService(db)
    service.archive(asset_id)

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )
