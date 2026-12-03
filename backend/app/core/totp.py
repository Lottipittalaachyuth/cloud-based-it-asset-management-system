import os
from datetime import datetime, timezone
from hmac import compare_digest

import pyotp
from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException

from app.core.security import authentication_error


def encryption() -> Fernet:
    try:
        return Fernet(os.getenv("MFA_ENCRYPTION_KEY", ""))
    except (ValueError, TypeError) as exc:
        raise HTTPException(503, "Authenticator verification is unavailable") from exc


def encrypted_secret(secret: str) -> str:
    return encryption().encrypt(secret.encode()).decode()


def verify_totp(secret: str, code: str | None, last_step: int | None) -> int:
    if code is None:
        raise authentication_error()
    try:
        verifier = pyotp.TOTP(encryption().decrypt(secret).decode())
    except InvalidToken as exc:
        raise HTTPException(503, "Authenticator verification is unavailable") from exc

    current_step = int(datetime.now(timezone.utc).timestamp()) // verifier.interval
    for step in (current_step, current_step - 1):
        if (last_step is None or step > last_step) and compare_digest(verifier.generate_otp(step), code):
            return step
    raise authentication_error()
