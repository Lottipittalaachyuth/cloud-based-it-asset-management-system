from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select

from app.api.auth import Database, current_user
from app.models.notification import Notification
from app.models.user import User

router = APIRouter(prefix="/notifications", tags=["Notifications"])


class NotificationView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    asset_id: UUID
    kind: str
    delivered_at: datetime


@router.get("", response_model=list[NotificationView])
def notifications(
    db: Database,
    user: Annotated[User, Depends(current_user)],
    offset: Annotated[int, Query(ge=0)] = 0,
):
    return db.scalars(
        select(Notification)
        .where(Notification.recipient_id == user.id, Notification.delivered_at.is_not(None))
        .order_by(Notification.delivered_at.desc(), Notification.id)
        .offset(offset)
        .limit(100)
    ).all()
