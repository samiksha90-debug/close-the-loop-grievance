"""Notification helper service."""

from __future__ import annotations

from sqlalchemy.orm import Session

from database.models import Notification


def create_notification(
    db: Session,
    user_id: int,
    title: str,
    message: str,
    grievance_id: int | None = None,
    commit: bool = True,
) -> Notification:
    note = Notification(
        user_id=user_id,
        grievance_id=grievance_id,
        title=title.strip()[:160],
        message=message.strip(),
        is_read=False,
    )
    db.add(note)
    if commit:
        db.commit()
        db.refresh(note)
    else:
        db.flush()
    return note


def serialize_notification(note: Notification) -> dict:
    return {
        "id": note.id,
        "user_id": note.user_id,
        "grievance_id": note.grievance_id,
        "title": note.title,
        "message": note.message,
        "is_read": note.is_read,
        "created_at": note.created_at.isoformat() if note.created_at else None,
    }
