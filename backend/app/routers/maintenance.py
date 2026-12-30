from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.database.session import get_db
from app.models import Computer, MaintenanceRecord, SparePart, User, UserRole
from app.schemas import (
    MaintenanceCreate,
    MaintenanceOut,
    SparePartCreate,
    SparePartOut,
    SparePartUpdate,
)
from app.services.audit import log_audit
from app.services.intelligence import get_maintenance_recommendations, get_recurring_faults
from app.services.serializers import serialize_maintenance, serialize_spare_part
from app.utils.deps import get_client_ip, get_current_user, require_roles

router = APIRouter(prefix="/maintenance", tags=["Maintenance & Spare Parts"])


@router.get("", response_model=List[MaintenanceOut])
def list_maintenance_records(
    computer_id: Optional[int] = Query(default=None),
    technician_id: Optional[int] = Query(default=None),
    maintenance_type: Optional[str] = Query(default=None),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    search: Optional[str] = Query(default=None),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.LAB_ASSISTANT, UserRole.TECHNICIAN)),
    db: Session = Depends(get_db),
):
    stmt = select(MaintenanceRecord).options(
        joinedload(MaintenanceRecord.computer).joinedload(Computer.laboratory),
        joinedload(MaintenanceRecord.technician),
        joinedload(MaintenanceRecord.complaint),
    )
    if computer_id is not None:
        stmt = stmt.where(MaintenanceRecord.computer_id == computer_id)
    if technician_id is not None:
        stmt = stmt.where(MaintenanceRecord.technician_id == technician_id)
    if maintenance_type:
        stmt = stmt.where(MaintenanceRecord.maintenance_type == maintenance_type.upper())
    if date_from:
        stmt = stmt.where(MaintenanceRecord.repair_date >= date_from)
    if date_to:
        stmt = stmt.where(MaintenanceRecord.repair_date <= date_to)
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                MaintenanceRecord.diagnosis.ilike(term),
                MaintenanceRecord.repair_description.ilike(term),
                MaintenanceRecord.replaced_components.ilike(term),
            )
        )

    records = db.scalars(stmt.order_by(MaintenanceRecord.repair_date.desc(), MaintenanceRecord.id.desc())).all()
    return [MaintenanceOut(**serialize_maintenance(r)) for r in records]


@router.post("", response_model=MaintenanceOut, status_code=status.HTTP_201_CREATED)
def create_maintenance_record(
    payload: MaintenanceCreate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.LAB_ASSISTANT, UserRole.TECHNICIAN)),
    db: Session = Depends(get_db),
):
    pc = db.get(Computer, payload.computer_id)
    if not pc:
        raise HTTPException(status_code=404, detail="Computer not found.")

    record = MaintenanceRecord(
        computer_id=payload.computer_id,
        complaint_id=payload.complaint_id,
        technician_id=actor.id,
        maintenance_type=payload.maintenance_type.value,
        diagnosis=payload.diagnosis.strip(),
        repair_description=payload.repair_description.strip(),
        replaced_components=payload.replaced_components.strip() if payload.replaced_components else None,
        repair_cost=payload.repair_cost,
        repair_date=payload.repair_date,
        next_scheduled_date=payload.next_scheduled_date,
        status=payload.status.value,
        resolution_remarks=payload.resolution_remarks,
    )
    db.add(record)
    db.flush()
    log_audit(
        db,
        user_id=actor.id,
        action="MAINTENANCE_RECORDED",
        entity_type="MAINTENANCE",
        entity_id=record.id,
        summary=f"Recorded {record.maintenance_type} maintenance for {pc.computer_code}",
        ip_address=get_client_ip(request),
    )
    db.commit()
    loaded = db.scalar(
        select(MaintenanceRecord)
        .options(
            joinedload(MaintenanceRecord.computer).joinedload(Computer.laboratory),
            joinedload(MaintenanceRecord.technician),
            joinedload(MaintenanceRecord.complaint),
        )
        .where(MaintenanceRecord.id == record.id)
    )
    return MaintenanceOut(**serialize_maintenance(loaded))


@router.get("/recurring-faults")
def recurring_faults(
    threshold: int = Query(default=2, ge=2, le=20),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_recurring_faults(db, threshold=threshold)


@router.get("/recommendations")
def maintenance_recommendations(
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.LAB_ASSISTANT, UserRole.TECHNICIAN)),
    db: Session = Depends(get_db),
):
    return {
        "methodology": "Deterministic rule-based analysis of complaint history, replacement frequency, and 90-day preventive intervals.",
        "recommendations": get_maintenance_recommendations(db),
    }


@router.get("/spare-parts", response_model=List[SparePartOut])
def list_spare_parts(
    low_stock_only: bool = Query(default=False),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.LAB_ASSISTANT, UserRole.TECHNICIAN)),
    db: Session = Depends(get_db),
):
    stmt = select(SparePart)
    if low_stock_only:
        stmt = stmt.where(SparePart.quantity <= SparePart.min_threshold)
    parts = db.scalars(stmt.order_by(SparePart.part_code)).all()
    return [SparePartOut(**serialize_spare_part(p)) for p in parts]


@router.post("/spare-parts", response_model=SparePartOut, status_code=status.HTTP_201_CREATED)
def create_spare_part(
    payload: SparePartCreate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.TECHNICIAN)),
    db: Session = Depends(get_db),
):
    if db.scalar(select(SparePart).where(SparePart.part_code == payload.part_code)):
        raise HTTPException(status_code=409, detail=f"Spare part code '{payload.part_code}' already exists.")
    part = SparePart(**payload.model_dump())
    db.add(part)
    db.flush()
    log_audit(
        db,
        user_id=actor.id,
        action="SPARE_PART_CREATED",
        entity_type="SPARE_PART",
        entity_id=part.part_code,
        summary=f"Added spare part {part.part_code} ({part.name})",
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(part)
    return SparePartOut(**serialize_spare_part(part))


@router.put("/spare-parts/{part_id}", response_model=SparePartOut)
def update_spare_part(
    part_id: int,
    payload: SparePartUpdate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.TECHNICIAN)),
    db: Session = Depends(get_db),
):
    part = db.get(SparePart, part_id)
    if not part:
        raise HTTPException(status_code=404, detail="Spare part not found.")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(part, field, value)
    log_audit(
        db,
        user_id=actor.id,
        action="SPARE_PART_UPDATED",
        entity_type="SPARE_PART",
        entity_id=part.part_code,
        summary=f"Updated spare part {part.part_code} (qty={part.quantity})",
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(part)
    return SparePartOut(**serialize_spare_part(part))
