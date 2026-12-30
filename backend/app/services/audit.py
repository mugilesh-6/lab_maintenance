from typing import Any, Iterable, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AuditLog, Notification, User


def log_audit(
    db: Session,
    *,
    user_id: Optional[int],
    action: str,
    entity_type: str,
    entity_id: Optional[Any] = None,
    summary: str,
    details: Optional[dict] = None,
    ip_address: Optional[str] = None,
) -> AuditLog:
    entry = AuditLog(
        user_id=user_id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        summary=summary[:280],
        details=details,
        ip_address=ip_address,
    )
    db.add(entry)
    return entry


def create_notification(
    db: Session,
    *,
    user_id: int,
    title: str,
    message: str,
    notification_type: str = "SYSTEM",
    related_entity_type: Optional[str] = None,
    related_entity_id: Optional[int] = None,
) -> Notification:
    note = Notification(
        user_id=user_id,
        title=title[:160],
        message=message,
        notification_type=notification_type,
        related_entity_type=related_entity_type,
        related_entity_id=related_entity_id,
    )
    db.add(note)
    return note


def notify_roles(
    db: Session,
    *,
    roles: Iterable[str],
    title: str,
    message: str,
    notification_type: str = "SYSTEM",
    related_entity_type: Optional[str] = None,
    related_entity_id: Optional[int] = None,
    exclude_user_id: Optional[int] = None,
) -> int:
    stmt = select(User.id).where(User.role.in_(list(roles)), User.is_active.is_(True))
    if exclude_user_id is not None:
        stmt = stmt.where(User.id != exclude_user_id)
    user_ids = db.scalars(stmt).all()
    for uid in user_ids:
        create_notification(
            db,
            user_id=uid,
            title=title,
            message=message,
            notification_type=notification_type,
            related_entity_type=related_entity_type,
            related_entity_id=related_entity_id,
        )
    return len(user_ids)
