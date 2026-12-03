from fastapi import APIRouter

from app.api.v1.assets import router as asset_router
from app.api.v1.categories import router as category_router


api_router = APIRouter(prefix="/api/v1")

api_router.include_router(category_router)
api_router.include_router(asset_router)
