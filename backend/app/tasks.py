import os
from datetime import datetime, timedelta, timezone
from urllib.parse import quote
from uuid import UUID

from celery import Celery
from sqlalchemy import or_, select, update

from app.models.notification import Notification


def broker_url():
    if url := os.getenv("CELERY_BROKER_URL"):
        return url
    user = quote(os.environ["RABBITMQ_DEFAULT_USER"], safe="")
    password = quote(os.environ["RABBITMQ_DEFAULT_PASS"], safe="")
    host = os.getenv("RABBITMQ_HOST", "127.0.0.1")
    return f"amqp://{user}:{password}@{host}:5672//"


app = Celery("itam", broker=broker_url())
app.conf.update(
    accept_content=["json"],
    task_ignore_result=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    broker_transport_options={"confirm_publish": True},
    beat_schedule={"publish-notifications": {"task": "app.tasks.publish_notifications", "schedule": 5.0}},
)


@app.task
def publish_notifications():
    from app.db.session import SessionLocal

    now = datetime.now(timezone.utc)
    retry_before = now - timedelta(minutes=2)
    with SessionLocal.begin() as session:
        pending = session.scalars(
            select(Notification)
            .where(
                Notification.delivered_at.is_(None),
                or_(Notification.queued_at.is_(None), Notification.queued_at < retry_before),
            )
            .order_by(Notification.created_at, Notification.id)
            .limit(25)
            .with_for_update(skip_locked=True)
        ).all()
        for item in pending:
            deliver_notification.apply_async(args=[str(item.id)], retry=False, confirm_timeout=5)
            item.queued_at = now


@app.task
def deliver_notification(notification_id: str):
    from app.db.session import SessionLocal

    # Broker redelivery may repeat this operation. The first update wins.
    with SessionLocal.begin() as session:
        session.execute(
            update(Notification)
            .where(Notification.id == UUID(notification_id), Notification.delivered_at.is_(None))
            .values(delivered_at=datetime.now(timezone.utc))
        )
