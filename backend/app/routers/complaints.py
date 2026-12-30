from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.database.session import get_db
from app.models import (
    ACTIVE_COMPLAINT_STATUSES,
    Complaint,
    ComplaintHistory,
    ComplaintSeverity,
    ComplaintStatus,
    Computer,
    FaultCategory,
    Feedback,
    TechnicianAssignment,
    User,
    UserRole,
)
from app.schemas import ComplaintOut, ComplaintReopenRequest, ComplaintStatusUpdateRequest
from app.services.audit import create_notification, log_audit, notify_roles
from app.services.intelligence import compute_sla_due_at, run_smart_escalation_check
from app.services.serializers import serialize_complaint
from app.services.ws_manager import ws_manager
from app.utils.deps import get_client_ip, get_current_user, require_roles
from app.utils.security import generate_reference_code, save_validated_image

router = APIRouter(prefix="/complaints", tags=["Complaints"])


def _load_complaint(db: Session, complaint_id: int) -> Complaint | None:
    return db.scalar(
        select(Complaint)
        .options(
            joinedload(Complaint.student),
            joinedload(Complaint.computer).joinedload(Computer.laboratory),
            joinedload(Complaint.history).joinedload(ComplaintHistory.updated_by),
            joinedload(Complaint.assignments).joinedload(TechnicianAssignment.technician),
            joinedload(Complaint.assignments).joinedload(TechnicianAssignment.assigned_by),
            joinedload(Complaint.feedback).joinedload(Feedback.student),
            joinedload(Complaint.feedback).joinedload(Feedback.technician),
        )
        .where(Complaint.id == complaint_id)
    )


@router.get("", response_model=List[ComplaintOut])
def list_complaints(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    severity: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    laboratory_id: Optional[int] = Query(default=None),
    computer_id: Optional[int] = Query(default=None),
    escalated_only: bool = Query(default=False),
    search: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Complaint).options(
        joinedload(Complaint.student),
        joinedload(Complaint.computer).joinedload(Computer.laboratory),
        joinedload(Complaint.assignments).joinedload(TechnicianAssignment.technician),
        joinedload(Complaint.feedback),
    )

    if current_user.role == UserRole.STUDENT.value:
        stmt = stmt.where(Complaint.student_id == current_user.id)
    elif current_user.role == UserRole.TECHNICIAN.value:
        assigned_ids = select(TechnicianAssignment.complaint_id).where(
            TechnicianAssignment.technician_id == current_user.id
        )
        stmt = stmt.where(Complaint.id.in_(assigned_ids))

    if status_filter:
        stmt = stmt.where(Complaint.status == status_filter.upper())
    if severity:
        stmt = stmt.where(Complaint.severity == severity.upper())
    if category:
        stmt = stmt.where(Complaint.category == category.upper())
    if computer_id is not None:
        stmt = stmt.where(Complaint.computer_id == computer_id)
    if laboratory_id is not None:
        stmt = stmt.join(Computer, Computer.id == Complaint.computer_id).where(
            Computer.laboratory_id == laboratory_id
        )
    if escalated_only:
        stmt = stmt.where(Complaint.is_escalated.is_(True))
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Complaint.reference_code.ilike(term),
                Complaint.title.ilike(term),
                Complaint.description.ilike(term),
            )
        )

    complaints = db.scalars(stmt.order_by(Complaint.created_at.desc())).unique().all()
    return [ComplaintOut(**serialize_complaint(c, include_details=False)) for c in complaints]


@router.get("/{complaint_id}", response_model=ComplaintOut)
def get_complaint(
    complaint_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    c = _load_complaint(db, complaint_id)
    if not c:
        raise HTTPException(status_code=404, detail="Complaint not found.")

    if current_user.role == UserRole.STUDENT.value and c.student_id != current_user.id:
        raise HTTPException(status_code=403, detail="You can only view your own complaints.")
    if current_user.role == UserRole.TECHNICIAN.value:
        is_assigned = any(a.technician_id == current_user.id for a in c.assignments)
        if not is_assigned:
            raise HTTPException(status_code=403, detail="This complaint is not assigned to you.")

    return ComplaintOut(**serialize_complaint(c, include_details=True))


@router.post("", response_model=ComplaintOut, status_code=status.HTTP_201_CREATED)
async def submit_complaint(
    request: Request,
    computer_id: int = Form(...),
    category: str = Form(...),
    title: str = Form(""),
    description: str = Form(...),
    severity: str = Form("MEDIUM"),
    reported_via_qr: bool = Form(False),
    image: Optional[UploadFile] = File(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    clean_desc = description.strip()
    if not clean_desc:
        raise HTTPException(status_code=400, detail="Complaint description cannot be empty.")

    try:
        cat_enum = FaultCategory(category.upper())
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid fault category '{category}'.")

    try:
        sev_enum = ComplaintSeverity(severity.upper())
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid severity '{severity}'.")

    pc = db.scalar(select(Computer).options(joinedload(Computer.laboratory)).where(Computer.id == computer_id))
    if not pc or not pc.is_active:
        raise HTTPException(status_code=404, detail="Selected computer does not exist or is inactive.")

    # Duplicate active complaint check (also enforced via PostgreSQL partial unique index)
    duplicate = db.scalar(
        select(Complaint).where(
            Complaint.computer_id == computer_id,
            Complaint.category == cat_enum.value,
            Complaint.status.in_(ACTIVE_COMPLAINT_STATUSES),
        )
    )
    if duplicate:
        raise HTTPException(
            status_code=409,
            detail=(
                f"An active {cat_enum.value} complaint ({duplicate.reference_code}) already exists "
                f"for {pc.computer_code}. Please track that ticket instead of submitting a duplicate."
            ),
        )

    image_path = None
    if image and image.filename:
        image_path = await save_validated_image(image, subfolder="complaints")

    final_title = title.strip() or f"{cat_enum.value.replace('_', ' ').title()} issue on {pc.computer_code}"
    due_at = compute_sla_due_at(sev_enum.value)

    complaint = Complaint(
        reference_code=generate_reference_code("CMP"),
        student_id=current_user.id,
        computer_id=pc.id,
        category=cat_enum.value,
        title=final_title[:160],
        description=clean_desc,
        severity=sev_enum.value,
        status=ComplaintStatus.REPORTED.value,
        image_path=image_path,
        reported_via_qr=reported_via_qr,
        due_at=due_at,
    )
    db.add(complaint)
    db.flush()

    db.add(
        ComplaintHistory(
            complaint_id=complaint.id,
            previous_status=None,
            new_status=ComplaintStatus.REPORTED.value,
            updated_by_id=current_user.id,
            remarks=(
                "Submitted via QR code scan." if reported_via_qr else "Submitted through fault reporting portal."
            ),
        )
    )

    # Mark computer FAULTY on HIGH/CRITICAL reports (explicitly labelled source)
    if sev_enum in (ComplaintSeverity.HIGH, ComplaintSeverity.CRITICAL) and pc.status == "AVAILABLE":
        pc.status = "FAULTY"
        pc.last_status_source = "COMPLAINT_REPORT"

    notify_roles(
        db,
        roles=[UserRole.ADMIN.value, UserRole.LAB_ASSISTANT.value],
        title=f"New {sev_enum.value} Fault: {complaint.reference_code}",
        message=f"{current_user.full_name} reported {cat_enum.value} issue on {pc.computer_code}.",
        notification_type="COMPLAINT",
        related_entity_type="COMPLAINT",
        related_entity_id=complaint.id,
        exclude_user_id=current_user.id,
    )
    log_audit(
        db,
        user_id=current_user.id,
        action="COMPLAINT_CREATED",
        entity_type="COMPLAINT",
        entity_id=complaint.reference_code,
        summary=f"Reported {cat_enum.value} ({sev_enum.value}) on {pc.computer_code}",
        ip_address=get_client_ip(request),
    )
    db.commit()

    loaded = _load_complaint(db, complaint.id)
    ws_manager.broadcast_sync(
        "complaint_updated",
        {"complaint_id": complaint.id, "reference_code": complaint.reference_code, "status": complaint.status},
    )
    ws_manager.broadcast_sync(
        "computer_updated",
        {"computer_id": pc.id, "computer_code": pc.computer_code, "status": pc.status, "laboratory_id": pc.laboratory_id},
    )
    return ComplaintOut(**serialize_complaint(loaded, include_details=True))


@router.patch("/{complaint_id}/status", response_model=ComplaintOut)
def update_complaint_status(
    complaint_id: int,
    payload: ComplaintStatusUpdateRequest,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.LAB_ASSISTANT, UserRole.TECHNICIAN)),
    db: Session = Depends(get_db),
):
    c = _load_complaint(db, complaint_id)
    if not c:
        raise HTTPException(status_code=404, detail="Complaint not found.")

    if c.status == ComplaintStatus.CLOSED.value:
        raise HTTPException(
            status_code=400,
            detail="Closed complaints cannot be modified. The student may reopen it with a reason if unresolved.",
        )

    prev = c.status
    new_status = payload.status.value
    now = datetime.now(timezone.utc)

    # Students verify; admins/assistants can verify/close/reject; technicians update repair progress
    if actor.role == UserRole.TECHNICIAN.value:
        is_assigned = any(a.technician_id == actor.id for a in c.assignments)
        if not is_assigned:
            raise HTTPException(status_code=403, detail="You are not assigned to this complaint.")
        allowed_tech = {"IN_PROGRESS", "WAITING_FOR_PARTS", "RESOLVED"}
        if new_status not in allowed_tech:
            raise HTTPException(
                status_code=403,
                detail="Technicians may update status to IN_PROGRESS, WAITING_FOR_PARTS, or RESOLVED.",
            )

    c.status = new_status
    if new_status == ComplaintStatus.VERIFIED.value:
        c.verified_by_id = actor.id
        c.verified_at = now
        if c.computer.status == "AVAILABLE":
            c.computer.status = "FAULTY"
            c.computer.last_status_source = f"{actor.role}_VERIFY"
    elif new_status in (ComplaintStatus.IN_PROGRESS.value, ComplaintStatus.WAITING_FOR_PARTS.value):
        c.computer.status = "UNDER_MAINTENANCE"
        c.computer.last_status_source = f"{actor.role}_REPAIR"
    elif new_status == ComplaintStatus.RESOLVED.value:
        c.resolved_at = now
        c.resolution_remarks = payload.remarks or c.resolution_remarks
        c.computer.status = "AVAILABLE"
        c.computer.last_status_source = f"{actor.role}_RESOLVED"
    elif new_status == ComplaintStatus.CLOSED.value:
        c.closed_at = now
        c.resolution_remarks = payload.remarks or c.resolution_remarks
        c.computer.status = "AVAILABLE"
        c.computer.last_status_source = f"{actor.role}_CLOSED"
    elif new_status == ComplaintStatus.REJECTED.value:
        c.resolution_remarks = payload.remarks or c.resolution_remarks
        if c.computer.status == "FAULTY":
            c.computer.status = "AVAILABLE"
            c.computer.last_status_source = f"{actor.role}_REJECTED"

    db.add(
        ComplaintHistory(
            complaint_id=c.id,
            previous_status=prev,
            new_status=new_status,
            updated_by_id=actor.id,
            remarks=payload.remarks or f"Status updated from {prev} to {new_status}.",
        )
    )
    create_notification(
        db,
        user_id=c.student_id,
        title=f"Complaint Update: {c.reference_code}",
        message=f"Status changed from {prev} to {new_status}. {payload.remarks or ''}".strip(),
        notification_type="COMPLAINT",
        related_entity_type="COMPLAINT",
        related_entity_id=c.id,
    )
    log_audit(
        db,
        user_id=actor.id,
        action="COMPLAINT_STATUS_CHANGED",
        entity_type="COMPLAINT",
        entity_id=c.reference_code,
        summary=f"{c.reference_code}: {prev} -> {new_status}",
        details={"remarks": payload.remarks},
        ip_address=get_client_ip(request),
    )
    db.commit()

    loaded = _load_complaint(db, c.id)
    ws_manager.broadcast_sync(
        "complaint_updated",
        {"complaint_id": c.id, "reference_code": c.reference_code, "status": new_status},
    )
    ws_manager.broadcast_sync(
        "computer_updated",
        {"computer_id": c.computer.id, "computer_code": c.computer.computer_code, "status": c.computer.status, "laboratory_id": c.computer.laboratory_id},
    )
    return ComplaintOut(**serialize_complaint(loaded, include_details=True))


@router.post("/{complaint_id}/verify-repair", response_model=ComplaintOut)
def verify_repair(
    complaint_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    c = _load_complaint(db, complaint_id)
    if not c:
        raise HTTPException(status_code=404, detail="Complaint not found.")

    if current_user.role == UserRole.STUDENT.value and c.student_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only the reporting student or staff can verify this repair.")
    if current_user.role == UserRole.TECHNICIAN.value:
        raise HTTPException(status_code=403, detail="Technicians cannot self-verify their own repairs.")
    if c.status != ComplaintStatus.RESOLVED.value:
        raise HTTPException(status_code=400, detail="Only RESOLVED complaints can be verified and closed.")

    prev = c.status
    c.status = ComplaintStatus.CLOSED.value
    c.closed_at = datetime.now(timezone.utc)
    c.computer.status = "AVAILABLE"
    c.computer.last_status_source = f"{current_user.role}_VERIFIED_REPAIR"

    db.add(
        ComplaintHistory(
            complaint_id=c.id,
            previous_status=prev,
            new_status=ComplaintStatus.CLOSED.value,
            updated_by_id=current_user.id,
            remarks="Repair verified working and complaint closed.",
        )
    )
    log_audit(
        db,
        user_id=current_user.id,
        action="COMPLAINT_VERIFIED_CLOSED",
        entity_type="COMPLAINT",
        entity_id=c.reference_code,
        summary=f"Repair verified and closed for {c.reference_code}",
        ip_address=get_client_ip(request),
    )
    db.commit()
    loaded = _load_complaint(db, c.id)
    ws_manager.broadcast_sync("complaint_updated", {"complaint_id": c.id, "status": "CLOSED"})
    return ComplaintOut(**serialize_complaint(loaded, include_details=True))


@router.post("/{complaint_id}/reopen", response_model=ComplaintOut)
def reopen_complaint(
    complaint_id: int,
    payload: ComplaintReopenRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    c = _load_complaint(db, complaint_id)
    if not c:
        raise HTTPException(status_code=404, detail="Complaint not found.")

    if current_user.role == UserRole.STUDENT.value and c.student_id != current_user.id:
        raise HTTPException(status_code=403, detail="You can only reopen your own complaints.")
    if c.status not in (ComplaintStatus.RESOLVED.value, ComplaintStatus.CLOSED.value):
        raise HTTPException(status_code=400, detail="Only RESOLVED or CLOSED complaints can be reopened.")

    prev = c.status
    c.status = ComplaintStatus.REOPENED.value
    c.reopen_reason = payload.reason.strip()
    c.due_at = compute_sla_due_at(c.severity)
    c.is_escalated = False
    c.computer.status = "FAULTY"
    c.computer.last_status_source = "COMPLAINT_REOPENED"

    db.add(
        ComplaintHistory(
            complaint_id=c.id,
            previous_status=prev,
            new_status=ComplaintStatus.REOPENED.value,
            updated_by_id=current_user.id,
            remarks=f"Reopened: {c.reopen_reason}",
        )
    )
    notify_roles(
        db,
        roles=[UserRole.ADMIN.value, UserRole.LAB_ASSISTANT.value],
        title=f"Complaint Reopened: {c.reference_code}",
        message=f"Reason: {c.reopen_reason}",
        notification_type="COMPLAINT",
        related_entity_type="COMPLAINT",
        related_entity_id=c.id,
    )
    log_audit(
        db,
        user_id=current_user.id,
        action="COMPLAINT_REOPENED",
        entity_type="COMPLAINT",
        entity_id=c.reference_code,
        summary=f"Reopened {c.reference_code}",
        details={"reason": c.reopen_reason},
        ip_address=get_client_ip(request),
    )
    db.commit()
    loaded = _load_complaint(db, c.id)
    ws_manager.broadcast_sync("complaint_updated", {"complaint_id": c.id, "status": "REOPENED"})
    ws_manager.broadcast_sync(
        "computer_updated",
        {"computer_id": c.computer.id, "computer_code": c.computer.computer_code, "status": "FAULTY", "laboratory_id": c.computer.laboratory_id},
    )
    return ComplaintOut(**serialize_complaint(loaded, include_details=True))


@router.post("/escalations/run")
def trigger_escalation_check(
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.LAB_ASSISTANT)),
    db: Session = Depends(get_db),
):
    escalated = run_smart_escalation_check(db, actor_user_id=actor.id)
    if escalated:
        ws_manager.broadcast_sync("escalation_triggered", {"count": len(escalated), "items": escalated})
    return {
        "escalated_count": len(escalated),
        "escalated": escalated,
        "message": f"SLA check completed. {len(escalated)} overdue complaint(s) escalated.",
    }
