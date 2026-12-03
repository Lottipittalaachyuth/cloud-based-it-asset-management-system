from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import access_token_subject, authentication_error
from app.db.session import get_db
from app.models.user import User

bearer = HTTPBearer(auto_error=False)
Database = Annotated[Session, Depends(get_db)]


def current_user(
    db: Database,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> User:
    if credentials is None:
        raise authentication_error()
    user = db.get(User, access_token_subject(credentials.credentials))
    if user is None or not user.is_active:
        raise authentication_error()
    return user


def inventory_manager(user: Annotated[User, Depends(current_user)]) -> User:
    if user.role not in {"manager", "admin"}:
        raise HTTPException(403, "Inventory manager access required")
    return user
