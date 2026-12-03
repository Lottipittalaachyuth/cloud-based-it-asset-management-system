from fastapi import FastAPI

from app.api.exception_handlers import (
    register_exception_handlers,
)
from app.api.v1.router import api_router


app = FastAPI(
    title="IT Asset Management System",
    description=(
        "REST API for managing IT assets, "
        "asset categories, and inventory operations."
    ),
    version="0.1.0",
)

register_exception_handlers(app)

app.include_router(api_router)


@app.get("/health", tags=["Health"])
def health() -> dict[str, str]:
    return {"status": "ok"}
