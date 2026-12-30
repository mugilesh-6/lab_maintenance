from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models import Computer, Laboratory, User, UserRole
from app.schemas import LaboratoryCreate, LaboratoryOut, LaboratoryUpdate
from app.services.audit import log_audit
from app.services.serializers import serialize_lab
from app.services.ws_manager import ws_manager
from app.utils.deps import get_client_ip, get_current_user, require_roles

router = APIRouter(prefix="/laboratories", tags=["Laboratories"])


@router.get("", response_model=List[LaboratoryOut])
def list_laboratories(
    building: Optional[str] = Query(default=None),
    floor: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    search: Optional[str] = Query(default=None),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Laboratory)
    if building:
        stmt = stmt.where(Laboratory.building.ilike(f"%{building.strip()}%"))
    if floor:
        stmt = stmt.where(Laboratory.floor.ilike(f"%{floor.strip()}%"))
    if status_filter:
        stmt = stmt.where(Laboratory.status == status_filter.upper())
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(Laboratory.name.ilike(term) | Laboratory.lab_code.ilike(term))
    labs = db.scalars(stmt.order_by(Laboratory.lab_code)).all()
    return [LaboratoryOut(**serialize_lab(db, lab)) for lab in labs]


@router.get("/{lab_id}", response_model=LaboratoryOut)
def get_laboratory(
    lab_id: int,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lab = db.get(Laboratory, lab_id)
    if not lab:
        raise HTTPException(status_code=404, detail="Laboratory not found.")
    return LaboratoryOut(**serialize_lab(db, lab))


@router.post("", response_model=LaboratoryOut, status_code=status.HTTP_201_CREATED)
def create_laboratory(
    payload: LaboratoryCreate,
    request: Request,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    if db.scalar(select(Laboratory).where(Laboratory.lab_code == payload.lab_code)):
        raise HTTPException(status_code=409, detail=f"Laboratory code '{payload.lab_code}' already exists.")

    lab = Laboratory(
        lab_code=payload.lab_code,
        name=payload.name.strip(),
        building=payload.building.strip(),
        floor=payload.floor.strip(),
        description=payload.description,
        capacity=payload.capacity,
        status=payload.status.value,
    )
    db.add(lab)
    db.flush()
    log_audit(
        db,
        user_id=admin.id,
        action="LAB_CREATED",
        entity_type="LABORATORY",
        entity_id=lab.id,
        summary=f"Created laboratory {lab.lab_code} — {lab.name}",
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(lab)
    ws_manager.broadcast_sync("lab_updated", {"lab_id": lab.id, "action": "created"})
    return LaboratoryOut(**serialize_lab(db, lab))


@router.put("/{lab_id}", response_model=LaboratoryOut)
def update_laboratory(
    lab_id: int,
    payload: LaboratoryUpdate,
    request: Request,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    lab = db.get(Laboratory, lab_id)
    if not lab:
        raise HTTPException(status_code=404, detail="Laboratory not found.")

    if payload.name is not None:
        lab.name = payload.name.strip()
    if payload.building is not None:
        lab.building = payload.building.strip()
    if payload.floor is not None:
        lab.floor = payload.floor.strip()
    if payload.description is not None:
        lab.description = payload.description
    if payload.capacity is not None:
        lab.capacity = payload.capacity
    if payload.status is not None:
        lab.status = payload.status.value

    log_audit(
        db,
        user_id=admin.id,
        action="LAB_UPDATED",
        entity_type="LABORATORY",
        entity_id=lab.id,
        summary=f"Updated laboratory {lab.lab_code} (status={lab.status})",
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(lab)
    ws_manager.broadcast_sync("lab_updated", {"lab_id": lab.id, "action": "updated"})
    return LaboratoryOut(**serialize_lab(db, lab))


@router.delete("/{lab_id}")
def delete_or_deactivate_laboratory(
    lab_id: int,
    request: Request,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    lab = db.get(Laboratory, lab_id)
    if not lab:
        raise HTTPException(status_code=404, detail="Laboratory not found.")

    comp_count = db.scalar(
        select(func.count(Computer.id)).where(Computer.laboratory_id == lab.id)
    ) or 0

    if comp_count > 0:
        lab.status = "INACTIVE"
        log_audit(
            db,
            user_id=admin.id,
            action="LAB_DEACTIVATED",
            entity_type="LABORATORY",
            entity_id=lab.id,
            summary=f"Safely deactivated {lab.lab_code} ({comp_count} computers attached)",
            ip_address=get_client_ip(request),
        )
        db.commit()
        ws_manager.broadcast_sync("lab_updated", {"lab_id": lab.id, "action": "deactivated"})
        return {
            "message": f"Laboratory has {comp_count} registered computers, so it was safely marked INACTIVE.",
            "action": "deactivated",
        }

    db.delete(lab)
    log_audit(
        db,
        user_id=admin.id,
        action="LAB_DELETED",
        entity_type="LABORATORY",
        entity_id=lab_id,
        summary=f"Deleted empty laboratory {lab.lab_code}",
        ip_address=get_client_ip(request),
    )
    db.commit()
    ws_manager.broadcast_sync("lab_updated", {"lab_id": lab_id, "action": "deleted"})
    return {"message": "Laboratory deleted successfully.", "action": "deleted"}
