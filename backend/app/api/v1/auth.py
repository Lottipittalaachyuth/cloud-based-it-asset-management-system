from typing import Annotated, Literal
from uuid import UUID

import pyotp
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.auth import Database, current_user
from app.core.exceptions import ConflictError
from app.core.rate_limit import limit_authentication
from app.core.security import (
    ACCESS_TOKEN_SECONDS,
    UNKNOWN_PASSWORD_HASH,
    authentication_error,
    issue_access_token,
    password_hasher,
    verify_password,
)
from app.core.totp import encrypted_secret, verify_totp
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


OtpCode = Annotated[str, StringConstraints(pattern=r"^[0-9]{6}$")]


class Login(Credentials):
    otp_code: OtpCode | None = None


class Enrollment(BaseModel):
    password: Annotated[str, Field(min_length=1, max_length=128)]


class EnrollmentConfirmation(BaseModel):
    otp_code: OtpCode


class AuthenticatorSetup(BaseModel):
    provisioning_uri: str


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


@router.post("/register", dependencies=[Depends(limit_authentication)], status_code=201, response_model=Account)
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


@router.post("/login", dependencies=[Depends(limit_authentication)], response_model=AccessToken)
def login(payload: Login, response: Response, db: Database):
    user = db.scalar(select(User).where(User.email == payload.email.casefold()).with_for_update())
    encoded = user.password_hash if user else UNKNOWN_PASSWORD_HASH
    if not verify_password(encoded, payload.password) or user is None or not user.is_active:
        raise authentication_error()
    if user.totp_last_step is not None:
        user.totp_last_step = verify_totp(user.totp_secret, payload.otp_code, user.totp_last_step)
    token = issue_access_token(user.id, user.token_version)
    if password_hasher.check_needs_rehash(encoded):
        user.password_hash = password_hasher.hash(payload.password)
    db.commit()
    response.headers["Cache-Control"] = "no-store"
    return AccessToken(access_token=token)


@router.get("/me", response_model=Account)
def me(user: Annotated[User, Depends(current_user)]):
    return user


def lock_account(db: Database, user: User) -> User:
    token_version = user.token_version
    account = db.get(User, user.id, with_for_update=True, populate_existing=True)
    if account is None or not account.is_active or account.token_version != token_version:
        raise authentication_error()
    return account


@router.post("/mfa/setup", dependencies=[Depends(limit_authentication)], response_model=AuthenticatorSetup)
def setup_mfa(
    payload: Enrollment,
    response: Response,
    db: Database,
    user: Annotated[User, Depends(current_user)],
):
    account = lock_account(db, user)
    if not verify_password(account.password_hash, payload.password):
        raise authentication_error()
    if account.totp_last_step is not None:
        raise ConflictError("An authenticator is already enabled")
    secret = pyotp.random_base32()
    account.totp_secret = encrypted_secret(secret)
    db.commit()
    response.headers["Cache-Control"] = "no-store"
    return AuthenticatorSetup(
        provisioning_uri=pyotp.TOTP(secret).provisioning_uri(
            name=account.email, issuer_name="IT Asset Management"
        )
    )


@router.post("/mfa/confirm", dependencies=[Depends(limit_authentication)], status_code=204)
def confirm_mfa(
    payload: EnrollmentConfirmation,
    db: Database,
    user: Annotated[User, Depends(current_user)],
):
    account = lock_account(db, user)
    if account.totp_secret is None or account.totp_last_step is not None:
        raise ConflictError("No pending authenticator enrollment")
    account.totp_last_step = verify_totp(account.totp_secret, payload.otp_code, None)
    account.token_version += 1
    db.commit()
