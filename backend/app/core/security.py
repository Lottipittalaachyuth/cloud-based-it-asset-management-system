import os
from datetime import datetime, timedelta, timezone
from uuid import UUID

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import HTTPException

ISSUER = "itam"
AUDIENCE = "itam-api"
ACCESS_TOKEN_SECONDS = 900
password_hasher = PasswordHasher()
# Use the same hash verification cost for unknown accounts.
UNKNOWN_PASSWORD_HASH = password_hasher.hash(os.urandom(32))


def verify_password(encoded: str, password: str) -> bool:
    try:
        return password_hasher.verify(encoded, password)
    except (InvalidHashError, VerificationError):
        return False


def signing_key() -> str:
    key = os.getenv("JWT_SIGNING_KEY", "")
    if len(key.encode()) < 32:
        raise HTTPException(503, "Authentication is unavailable")
    return key


def authentication_error() -> HTTPException:
    return HTTPException(401, "Invalid credentials", headers={"WWW-Authenticate": "Bearer"})


def issue_access_token(subject: UUID, token_version: int) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": str(subject),
            "ver": token_version,
            "iss": ISSUER,
            "aud": AUDIENCE,
            "iat": now,
            "exp": now + timedelta(seconds=ACCESS_TOKEN_SECONDS),
        },
        signing_key(),
        algorithm="HS256",
    )


def access_token_subject(token: str) -> tuple[UUID, int]:
    try:
        claims = jwt.decode(
            token,
            signing_key(),
            algorithms=["HS256"],
            issuer=ISSUER,
            audience=AUDIENCE,
            options={"require": ["sub", "iss", "aud", "iat", "exp", "ver"]},
        )
        if type(claims["ver"]) is not int:
            raise ValueError("Invalid token version")
        return UUID(claims["sub"]), claims["ver"]
    except (jwt.InvalidTokenError, ValueError) as exc:
        raise authentication_error() from exc
