from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.database.session import get_db
from app.models import (
    ACTIVE_COMPLAINT_STATUSES,
    Complaint,
    Computer,
    Laboratory,
    MaintenanceRecord,
    User,
    UserRole,
)
from app.schemas import (
    ComputerCreate,
    ComputerOut,
    ComputerStatusUpdate,
    ComputerUpdate,
    MaintenanceOut,
)
from app.services.audit import log_audit
from app.services.serializers import serialize_complaint, serialize_computer, serialize_maintenance
from app.services.ws_manager import ws_manager
from app.utils.deps import get_client_ip, get_current_user, require_roles
from app.utils.security import generate_qr_token

router = APIRouter(prefix="/computers", tags=["Computers"])


def _complaint_counts(db: Session, computer_ids: List[int]) -> tuple[dict, dict]:
    if not computer_ids:
        return {}, {}
    total_rows = db.execute(
        select(Complaint.computer_id, func.count(Complaint.id))
        .where(Complaint.computer_id.in_(computer_ids))
        .group_by(Complaint.computer_id)
    ).all()
    active_rows = db.execute(
        select(Complaint.computer_id, func.count(Complaint.id))
        .where(
            Complaint.computer_id.in_(computer_ids),
            Complaint.status.in_(ACTIVE_COMPLAINT_STATUSES),
        )
        .group_by(Complaint.computer_id)
    ).all()
    return dict(active_rows), dict(total_rows)


@router.get("", response_model=List[ComputerOut])
def list_computers(
    laboratory_id: Optional[int] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    search: Optional[str] = Query(default=None),
    include_inactive: bool = Query(default=False),
    sort: str = Query(default="code_asc", pattern="^(code_asc|code_desc|status|recent)$"),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Computer).options(joinedload(Computer.laboratory))
    if not include_inactive:
        stmt = stmt.where(Computer.is_active.is_(True))
    if laboratory_id is not None:
        stmt = stmt.where(Computer.laboratory_id == laboratory_id)
    if status_filter:
        stmt = stmt.where(Computer.status == status_filter.upper())
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Computer.computer_code.ilike(term),
                Computer.name.ilike(term),
                Computer.ip_address.ilike(term),
                Computer.operating_system.ilike(term),
            )
        )

    if sort == "code_desc":
        stmt = stmt.order_by(Computer.computer_code.desc())
    elif sort == "status":
        stmt = stmt.order_by(Computer.status, Computer.computer_code)
    elif sort == "recent":
        stmt = stmt.order_by(Computer.updated_at.desc())
    else:
        stmt = stmt.order_by(Computer.computer_code.asc())

    computers = db.scalars(stmt).all()
    active_map, total_map = _complaint_counts(db, [c.id for c in computers])
    return [
        ComputerOut(**serialize_computer(c, active_map.get(c.id, 0), total_map.get(c.id, 0)))
        for c in computers
    ]


@router.get("/{computer_id}", response_model=ComputerOut)
def get_computer(
    computer_id: int,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pc = db.scalar(
        select(Computer).options(joinedload(Computer.laboratory)).where(Computer.id == computer_id)
    )
    if not pc:
        raise HTTPException(status_code=404, detail="Computer not found.")
    active_map, total_map = _complaint_counts(db, [pc.id])
    return ComputerOut(**serialize_computer(pc, active_map.get(pc.id, 0), total_map.get(pc.id, 0)))


@router.get("/{computer_id}/history")
def get_computer_history(
    computer_id: int,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pc = db.scalar(
        select(Computer).options(joinedload(Computer.laboratory)).where(Computer.id == computer_id)
    )
    if not pc:
        raise HTTPException(status_code=404, detail="Computer not found.")

    complaints = db.scalars(
        select(Complaint)
        .options(joinedload(Complaint.student), joinedload(Complaint.computer).joinedload(Computer.laboratory))
        .where(Complaint.computer_id == computer_id)
        .order_by(Complaint.created_at.desc())
    ).all()
    maintenance = db.scalars(
        select(MaintenanceRecord)
        .options(joinedload(MaintenanceRecord.technician), joinedload(MaintenanceRecord.complaint))
        .where(MaintenanceRecord.computer_id == computer_id)
        .order_by(MaintenanceRecord.repair_date.desc())
    ).all()

    return {
        "computer": serialize_computer(pc),
        "complaints": [serialize_complaint(c) for c in complaints],
        "maintenance_records": [MaintenanceOut(**serialize_maintenance(m)).model_dump() for m in maintenance],
    }


@router.post("", response_model=ComputerOut, status_code=status.HTTP_201_CREATED)
def create_computer(
    payload: ComputerCreate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.LAB_ASSISTANT)),
    db: Session = Depends(get_db),
):
    lab = db.get(Laboratory, payload.laboratory_id)
    if not lab:
        raise HTTPException(status_code=404, detail="Selected laboratory does not exist.")

    existing = db.scalar(select(Computer).where(Computer.computer_code == payload.computer_code))
    if existing:
        raise HTTPException(
            status_code=409,
            detail=f"Computer ID '{payload.computer_code}' already exists in inventory.",
        )

    pc = Computer(
        computer_code=payload.computer_code,
        name=payload.name.strip(),
        laboratory_id=payload.laboratory_id,
        ip_address=payload.ip_address,
        processor=payload.processor,
        ram=payload.ram,
        operating_system=payload.operating_system,
        installation_date=payload.installation_date,
        status=payload.status.value,
        qr_token=generate_qr_token(),
        last_status_source=f"{actor.role}_CREATE",
        is_active=True,
        notes=payload.notes,
    )
    db.add(pc)
    db.flush()
    log_audit(
        db,
        user_id=actor.id,
        action="COMPUTER_ADDED",
        entity_type="COMPUTER",
        entity_id=pc.computer_code,
        summary=f"Added computer {pc.computer_code} to {lab.lab_code}",
        ip_address=get_client_ip(request),
    )
    db.commit()
    pc = db.scalar(select(Computer).options(joinedload(Computer.laboratory)).where(Computer.id == pc.id))
    ws_manager.broadcast_sync(
        "computer_updated",
        {"computer_id": pc.id, "computer_code": pc.computer_code, "status": pc.status, "laboratory_id": pc.laboratory_id},
    )
    return ComputerOut(**serialize_computer(pc, 0, 0))


@router.put("/{computer_id}", response_model=ComputerOut)
def update_computer(
    computer_id: int,
    payload: ComputerUpdate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.LAB_ASSISTANT)),
    db: Session = Depends(get_db),
):
    pc = db.get(Computer, computer_id)
    if not pc:
        raise HTTPException(status_code=404, detail="Computer not found.")

    if payload.laboratory_id is not None:
        if not db.get(Laboratory, payload.laboratory_id):
            raise HTTPException(status_code=404, detail="Target laboratory does not exist.")
        pc.laboratory_id = payload.laboratory_id

    for field in ("name", "ip_address", "processor", "ram", "operating_system", "installation_date", "is_active", "notes"):
        val = getattr(payload, field)
        if val is not None:
            setattr(pc, field, val.strip() if isinstance(val, str) else val)

    if payload.status is not None and payload.status.value != pc.status:
        pc.status = payload.status.value
        pc.last_status_source = f"{actor.role}_UPDATE"

    log_audit(
        db,
        user_id=actor.id,
        action="COMPUTER_UPDATED",
        entity_type="COMPUTER",
        entity_id=pc.computer_code,
        summary=f"Updated computer {pc.computer_code} (status={pc.status})",
        ip_address=get_client_ip(request),
    )
    db.commit()
    pc = db.scalar(select(Computer).options(joinedload(Computer.laboratory)).where(Computer.id == pc.id))
    active_map, total_map = _complaint_counts(db, [pc.id])
    ws_manager.broadcast_sync(
        "computer_updated",
        {"computer_id": pc.id, "computer_code": pc.computer_code, "status": pc.status, "laboratory_id": pc.laboratory_id},
    )
    return ComputerOut(**serialize_computer(pc, active_map.get(pc.id, 0), total_map.get(pc.id, 0)))


@router.patch("/{computer_id}/status", response_model=ComputerOut)
def update_computer_status(
    computer_id: int,
    payload: ComputerStatusUpdate,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.LAB_ASSISTANT, UserRole.TECHNICIAN)),
    db: Session = Depends(get_db),
):
    pc = db.get(Computer, computer_id)
    if not pc:
        raise HTTPException(status_code=404, detail="Computer not found.")

    prev = pc.status
    pc.status = payload.status.value
    pc.last_status_source = f"{actor.role}_MANUAL"
    if payload.notes is not None:
        pc.notes = payload.notes

    log_audit(
        db,
        user_id=actor.id,
        action="COMPUTER_STATUS_CHANGED",
        entity_type="COMPUTER",
        entity_id=pc.computer_code,
        summary=f"Status of {pc.computer_code} changed {prev} -> {pc.status}",
        details={"previous_status": prev, "new_status": pc.status},
        ip_address=get_client_ip(request),
    )
    db.commit()
    pc = db.scalar(select(Computer).options(joinedload(Computer.laboratory)).where(Computer.id == pc.id))
    active_map, total_map = _complaint_counts(db, [pc.id])
    ws_manager.broadcast_sync(
        "computer_updated",
        {
            "computer_id": pc.id,
            "computer_code": pc.computer_code,
            "status": pc.status,
            "previous_status": prev,
            "laboratory_id": pc.laboratory_id,
            "source": pc.last_status_source,
        },
    )
    return ComputerOut(**serialize_computer(pc, active_map.get(pc.id, 0), total_map.get(pc.id, 0)))


@router.delete("/{computer_id}")
def deactivate_computer(
    computer_id: int,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.LAB_ASSISTANT)),
    db: Session = Depends(get_db),
):
    pc = db.get(Computer, computer_id)
    if not pc:
        raise HTTPException(status_code=404, detail="Computer not found.")
    pc.is_active = False
    pc.status = "OFFLINE"
    pc.last_status_source = f"{actor.role}_DEACTIVATE"
    log_audit(
        db,
        user_id=actor.id,
        action="COMPUTER_DEACTIVATED",
        entity_type="COMPUTER",
        entity_id=pc.computer_code,
        summary=f"Deactivated computer {pc.computer_code}",
        ip_address=get_client_ip(request),
    )
    db.commit()
    ws_manager.broadcast_sync(
        "computer_updated",
        {"computer_id": pc.id, "computer_code": pc.computer_code, "status": "OFFLINE", "laboratory_id": pc.laboratory_id},
    )
    return {"message": f"Computer {pc.computer_code} has been deactivated safely."}
