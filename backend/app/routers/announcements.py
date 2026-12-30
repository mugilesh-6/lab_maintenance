from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.database.session import get_db
from app.models import Announcement, User, UserRole
from app.schemas import AnnouncementCreate, AnnouncementOut, AnnouncementUpdate
from app.services.audit import log_audit, notify_roles
from app.services.serializers import serialize_announcement
from app.utils.deps import get_client_ip, get_current_user, require_roles

router = APIRouter(prefix="/announcements", tags=["Announcements"])


@router.get("", response_model=List[AnnouncementOut])
def list_announcements(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Announcement).options(
        joinedload(Announcement.created_by), joinedload(Announcement.laboratory)
    )
    if current_user.role not in (UserRole.ADMIN.value, UserRole.LAB_ASSISTANT.value):
        stmt = stmt.where(
            Announcement.status == "PUBLISHED",
            or_(Announcement.target_role == "ALL", Announcement.target_role == current_user.role),
        )
    elif status_filter:
        stmt = stmt.where(Announcement.status == status_filter.upper())

    rows = db.scalars(stmt.order_by(Announcement.created_at.desc())).all()
    return [AnnouncementOut(**serialize_announcement(a)) for a in rows]


@router.post("", response_model=AnnouncementOut, status_code=status.HTTP_201_CREATED)
def create_announcement(
    payload: AnnouncementCreate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.LAB_ASSISTANT)),
    db: Session = Depends(get_db),
):
    ann = Announcement(
        title=payload.title.strip(),
        content=payload.content.strip(),
        category=payload.category.value,
        status=payload.status.value,
        target_role=payload.target_role,
        laboratory_id=payload.laboratory_id,
        scheduled_for=payload.scheduled_for,
        expires_at=payload.expires_at,
        created_by_id=actor.id,
    )
    db.add(ann)
    db.flush()

    if ann.status == "PUBLISHED":
        target_roles = (
            [r.value for r in UserRole] if ann.target_role == "ALL" else [ann.target_role]
        )
        notify_roles(
            db,
            roles=target_roles,
            title=f"Announcement: {ann.title}",
            message=ann.content[:200],
            notification_type="ANNOUNCEMENT",
            related_entity_type="ANNOUNCEMENT",
            related_entity_id=ann.id,
            exclude_user_id=actor.id,
        )

    log_audit(
        db,
        user_id=actor.id,
        action="ANNOUNCEMENT_CREATED",
        entity_type="ANNOUNCEMENT",
        entity_id=ann.id,
        summary=f"Published announcement '{ann.title}' ({ann.category})",
        ip_address=get_client_ip(request),
    )
    db.commit()
    loaded = db.scalar(
        select(Announcement)
        .options(joinedload(Announcement.created_by), joinedload(Announcement.laboratory))
        .where(Announcement.id == ann.id)
    )
    return AnnouncementOut(**serialize_announcement(loaded))


@router.put("/{announcement_id}", response_model=AnnouncementOut)
def update_announcement(
    announcement_id: int,
    payload: AnnouncementUpdate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.LAB_ASSISTANT)),
    db: Session = Depends(get_db),
):
    ann = db.get(Announcement, announcement_id)
    if not ann:
        raise HTTPException(status_code=404, detail="Announcement not found.")

    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        if hasattr(v, "value"):
            setattr(ann, k, v.value)
        else:
            setattr(ann, k, v)

    log_audit(
        db,
        user_id=actor.id,
        action="ANNOUNCEMENT_UPDATED",
        entity_type="ANNOUNCEMENT",
        entity_id=ann.id,
        summary=f"Updated announcement '{ann.title}' (status={ann.status})",
        ip_address=get_client_ip(request),
    )
    db.commit()
    loaded = db.scalar(
        select(Announcement)
        .options(joinedload(Announcement.created_by), joinedload(Announcement.laboratory))
        .where(Announcement.id == ann.id)
    )
    return AnnouncementOut(**serialize_announcement(loaded))


@router.delete("/{announcement_id}")
def delete_announcement(
    announcement_id: int,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    ann = db.get(Announcement, announcement_id)
    if not ann:
        raise HTTPException(status_code=404, detail="Announcement not found.")
    db.delete(ann)
    log_audit(
        db,
        user_id=actor.id,
        action="ANNOUNCEMENT_DELETED",
        entity_type="ANNOUNCEMENT",
        entity_id=announcement_id,
        summary=f"Deleted announcement '{ann.title}'",
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"message": "Announcement deleted."}
