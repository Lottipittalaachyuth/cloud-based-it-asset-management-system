from fastapi import APIRouter, Depends

from app.api.auth import current_user, inventory_manager
from app.api.v1.auth import router as auth_router
from app.api.v1.assets import router as asset_router
from app.api.v1.categories import router as category_router
from app.api.v1.inventory import router as inventory_router
from app.api.v1.notifications import router as notification_router


api_router = APIRouter(prefix="/api/v1")

api_router.include_router(auth_router)
api_router.include_router(category_router, dependencies=[Depends(current_user)])
api_router.include_router(asset_router, dependencies=[Depends(inventory_manager)])
api_router.include_router(inventory_router)
api_router.include_router(notification_router)
