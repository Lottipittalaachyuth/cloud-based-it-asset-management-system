from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.core.exceptions import (
    ApplicationError,
    ConflictError,
    NotFoundError,
    ValidationError,
)


async def application_exception_handler(
    request: Request,
    exc: ApplicationError,
) -> JSONResponse:

    if isinstance(exc, NotFoundError):
        status_code = 404
        error_code = "NOT_FOUND"
        message = str(exc)

    elif isinstance(exc, ConflictError):
        status_code = 409
        error_code = "CONFLICT"
        message = str(exc)

    elif isinstance(exc, ValidationError):
        status_code = 422
        error_code = "VALIDATION_ERROR"
        message = str(exc)

    else:
        status_code = 500
        error_code = "INTERNAL_ERROR"
        message = "An internal application error occurred"

    return JSONResponse(
        status_code=status_code,
        content={
            "error": {
                "code": error_code,
                "message": message,
            }
        },
    )


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(
        ApplicationError,
        application_exception_handler,
    )
