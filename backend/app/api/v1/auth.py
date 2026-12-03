from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.auth import Database, current_user
from app.core.exceptions import ConflictError
from app.core.security import (
    ACCESS_TOKEN_SECONDS,
    UNKNOWN_PASSWORD_HASH,
    authentication_error,
    issue_access_token,
    password_hasher,
    verify_password,
)
from app.models.user import User

class AuthRoute(APIRoute):
    def get_route_handler(self):
        handle = super().get_route_handler()

        async def redact_validation_errors(request: Request):
            try:
                return await handle(request)
            except RequestValidationError:
                raise HTTPException(422, "Invalid authentication request") from None

        return redact_validation_errors


router = APIRouter(prefix="/auth", tags=["Authentication"], route_class=AuthRoute)


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: Annotated[EmailStr, Field(max_length=255)]
    password: Annotated[str, Field(min_length=1, max_length=128)]


class Registration(Credentials):
    full_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
    password: Annotated[str, Field(min_length=15, max_length=128)]


class Account(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    full_name: str
    email: str
    role: Literal["employee", "manager", "admin"]


class AccessToken(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int = ACCESS_TOKEN_SECONDS


@router.post("/register", status_code=201, response_model=Account)
def register(payload: Registration, db: Database):
    user = User(
        email=payload.email.casefold(),
        full_name=payload.full_name,
        password_hash=password_hasher.hash(payload.password),
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Account already exists") from exc
    return user


@router.post("/login", response_model=AccessToken)
def login(payload: Credentials, response: Response, db: Database):
    user = db.scalar(select(User).where(User.email == payload.email.casefold()))
    encoded = user.password_hash if user else UNKNOWN_PASSWORD_HASH
    if not verify_password(encoded, payload.password) or user is None or not user.is_active:
        raise authentication_error()
    token = issue_access_token(user.id)
    if password_hasher.check_needs_rehash(encoded):
        user.password_hash = password_hasher.hash(payload.password)
        db.commit()
    response.headers["Cache-Control"] = "no-store"
    return AccessToken(access_token=token)


@router.get("/me", response_model=Account)
def me(user: Annotated[User, Depends(current_user)]):
    return user
