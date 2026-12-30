"""Notification inbox routes."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.schemas import NotificationOut
from backend.security.privacy import AuthenticatedUser, get_current_user
from backend.services.notification_services import (
    list_actor_notifications,
    mark_notification_read,
)
from database.database import get_db, transaction_scope
from database.models import Notification

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=list[NotificationOut])
def get_my_notifications(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    unread_only: bool = Query(default=False),
) -> list[Notification]:
    return list_actor_notifications(db, actor=user.actor, unread_only=unread_only)


@router.post("/{notification_id}/read", response_model=NotificationOut)
def read_notification(
    notification_id: UUID,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Notification:
    with transaction_scope(db):
        return mark_notification_read(db, actor=user.actor, notification_id=notification_id)
