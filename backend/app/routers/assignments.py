from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.database.session import get_db
from app.models import (
    Complaint,
    ComplaintHistory,
    ComplaintStatus,
    Computer,
    MaintenanceRecord,
    TechnicianAssignment,
    User,
    UserRole,
)
from app.schemas import AssignTechnicianRequest, AssignmentOut, AssignmentRespondRequest
from app.services.audit import create_notification, log_audit, notify_roles
from app.services.serializers import serialize_assignment
from app.services.ws_manager import ws_manager
from app.utils.deps import get_client_ip, require_roles
from app.utils.security import save_validated_image

router = APIRouter(prefix="/assignments", tags=["Technician Assignments"])


@router.get("", response_model=List[AssignmentOut])
def list_assignments(
    mine_only: bool = False,
    status_filter: Optional[str] = None,
    current_user: User = Depends(
        require_roles(UserRole.ADMIN, UserRole.LAB_ASSISTANT, UserRole.TECHNICIAN)
    ),
    db: Session = Depends(get_db),
):
    stmt = select(TechnicianAssignment).options(
        joinedload(TechnicianAssignment.technician),
        joinedload(TechnicianAssignment.assigned_by),
    )
    if current_user.role == UserRole.TECHNICIAN.value or mine_only:
        stmt = stmt.where(TechnicianAssignment.technician_id == current_user.id)
    if status_filter:
        stmt = stmt.where(TechnicianAssignment.status == status_filter.upper())

    rows = db.scalars(stmt.order_by(TechnicianAssignment.assigned_at.desc())).all()
    return [AssignmentOut(**serialize_assignment(a)) for a in rows]


@router.post("/complaint/{complaint_id}", response_model=AssignmentOut, status_code=status.HTTP_201_CREATED)
def assign_technician(
    complaint_id: int,
    payload: AssignTechnicianRequest,
    request: Request,
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.LAB_ASSISTANT)),
    db: Session = Depends(get_db),
):
    complaint = db.scalar(
        select(Complaint).options(joinedload(Complaint.computer)).where(Complaint.id == complaint_id)
    )
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found.")
    if complaint.status in (ComplaintStatus.CLOSED.value, ComplaintStatus.REJECTED.value):
        raise HTTPException(status_code=400, detail="Cannot assign a technician to a closed or rejected complaint.")

    tech = db.get(User, payload.technician_id)
    if not tech or tech.role != UserRole.TECHNICIAN.value:
        raise HTTPException(status_code=404, detail="Selected user is not a registered technician.")
    if not tech.is_active:
        raise HTTPException(
            status_code=400,
            detail="Cannot assign a complaint to an inactive technician.",
        )

    # Mark any previous pending/accepted assignments as REASSIGNED
    existing = db.scalars(
        select(TechnicianAssignment).where(
            TechnicianAssignment.complaint_id == complaint.id,
            TechnicianAssignment.status.in_(["PENDING", "ACCEPTED"]),
        )
    ).all()
    for prev_a in existing:
        prev_a.status = "REASSIGNED"

    assignment = TechnicianAssignment(
        complaint_id=complaint.id,
        technician_id=tech.id,
        assigned_by_id=actor.id,
        status="PENDING",
    )
    db.add(assignment)

    prev_status = complaint.status
    complaint.status = ComplaintStatus.ASSIGNED.value
    if complaint.computer and complaint.computer.status == "AVAILABLE":
        complaint.computer.status = "FAULTY"
        complaint.computer.last_status_source = f"{actor.role}_ASSIGNED"

    db.add(
        ComplaintHistory(
            complaint_id=complaint.id,
            previous_status=prev_status,
            new_status=ComplaintStatus.ASSIGNED.value,
            updated_by_id=actor.id,
            remarks=payload.remarks or f"Assigned to technician {tech.full_name}.",
        )
    )
    create_notification(
        db,
        user_id=tech.id,
        title=f"New Repair Assignment: {complaint.reference_code}",
        message=f"{actor.full_name} assigned you a {complaint.severity} {complaint.category} issue on {complaint.computer.computer_code}.",
        notification_type="ASSIGNMENT",
        related_entity_type="COMPLAINT",
        related_entity_id=complaint.id,
    )
    log_audit(
        db,
        user_id=actor.id,
        action="COMPLAINT_ASSIGNED",
        entity_type="COMPLAINT",
        entity_id=complaint.reference_code,
        summary=f"Assigned {complaint.reference_code} to technician {tech.full_name}",
        ip_address=get_client_ip(request),
    )
    db.commit()

    loaded = db.scalar(
        select(TechnicianAssignment)
        .options(joinedload(TechnicianAssignment.technician), joinedload(TechnicianAssignment.assigned_by))
        .where(TechnicianAssignment.id == assignment.id)
    )
    ws_manager.broadcast_sync(
        "complaint_updated",
        {"complaint_id": complaint.id, "reference_code": complaint.reference_code, "status": "ASSIGNED"},
    )
    return AssignmentOut(**serialize_assignment(loaded))


@router.post("/{assignment_id}/respond", response_model=AssignmentOut)
def respond_to_assignment(
    assignment_id: int,
    payload: AssignmentRespondRequest,
    request: Request,
    tech: User = Depends(require_roles(UserRole.TECHNICIAN, UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    a = db.scalar(
        select(TechnicianAssignment)
        .options(
            joinedload(TechnicianAssignment.complaint).joinedload(Complaint.computer),
            joinedload(TechnicianAssignment.technician),
            joinedload(TechnicianAssignment.assigned_by),
        )
        .where(TechnicianAssignment.id == assignment_id)
    )
    if not a:
        raise HTTPException(status_code=404, detail="Assignment not found.")
    if tech.role == UserRole.TECHNICIAN.value and a.technician_id != tech.id:
        raise HTTPException(status_code=403, detail="You can only respond to your own assignments.")
    if a.status != "PENDING":
        raise HTTPException(status_code=400, detail=f"Assignment is already {a.status}.")

    now = datetime.now(timezone.utc)
    a.responded_at = now
    complaint = a.complaint
    prev_status = complaint.status

    if payload.action == "ACCEPT":
        a.status = "ACCEPTED"
        complaint.status = ComplaintStatus.IN_PROGRESS.value
        if complaint.computer:
            complaint.computer.status = "UNDER_MAINTENANCE"
            complaint.computer.last_status_source = "TECHNICIAN_ACCEPTED"
        remarks = f"Assignment accepted by {tech.full_name}. Repair in progress."
    else:
        reason = (payload.rejection_reason or "").strip()
        if len(reason) < 5:
            raise HTTPException(status_code=400, detail="Please provide a clear rejection reason (min 5 characters).")
        a.status = "REJECTED"
        a.rejection_reason = reason
        complaint.status = ComplaintStatus.VERIFIED.value
        remarks = f"Assignment rejected by {tech.full_name}: {reason}"
        notify_roles(
            db,
            roles=[UserRole.ADMIN.value, UserRole.LAB_ASSISTANT.value],
            title=f"Assignment Rejected: {complaint.reference_code}",
            message=f"{tech.full_name} rejected the assignment. Reason: {reason}",
            notification_type="ASSIGNMENT",
            related_entity_type="COMPLAINT",
            related_entity_id=complaint.id,
        )

    db.add(
        ComplaintHistory(
            complaint_id=complaint.id,
            previous_status=prev_status,
            new_status=complaint.status,
            updated_by_id=tech.id,
            remarks=remarks,
        )
    )
    log_audit(
        db,
        user_id=tech.id,
        action=f"ASSIGNMENT_{payload.action}ED",
        entity_type="ASSIGNMENT",
        entity_id=a.id,
        summary=remarks,
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(a)
    ws_manager.broadcast_sync(
        "complaint_updated",
        {"complaint_id": complaint.id, "reference_code": complaint.reference_code, "status": complaint.status},
    )
    if complaint.computer:
        ws_manager.broadcast_sync(
            "computer_updated",
            {"computer_id": complaint.computer.id, "computer_code": complaint.computer.computer_code, "status": complaint.computer.status, "laboratory_id": complaint.computer.laboratory_id},
        )
    return AssignmentOut(**serialize_assignment(a))


@router.post("/{assignment_id}/progress")
async def update_repair_progress(
    assignment_id: int,
    request: Request,
    new_status: str = Form(...),
    diagnosis_notes: str = Form(""),
    repair_description: str = Form(""),
    replaced_components: str = Form(""),
    repair_cost: str = Form("0"),
    resolution_remarks: str = Form(""),
    repair_image: Optional[UploadFile] = File(default=None),
    tech: User = Depends(require_roles(UserRole.TECHNICIAN, UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    a = db.scalar(
        select(TechnicianAssignment)
        .options(
            joinedload(TechnicianAssignment.complaint).joinedload(Complaint.computer),
            joinedload(TechnicianAssignment.technician),
        )
        .where(TechnicianAssignment.id == assignment_id)
    )
    if not a:
        raise HTTPException(status_code=404, detail="Assignment not found.")
    if tech.role == UserRole.TECHNICIAN.value and a.technician_id != tech.id:
        raise HTTPException(status_code=403, detail="You can only update your own assigned repairs.")

    target = new_status.upper()
    if target not in ("IN_PROGRESS", "WAITING_FOR_PARTS", "RESOLVED"):
        raise HTTPException(status_code=400, detail="Status must be IN_PROGRESS, WAITING_FOR_PARTS, or RESOLVED.")

    try:
        cost_dec = Decimal(repair_cost or "0")
        if cost_dec < 0:
            raise ValueError()
    except Exception:
        raise HTTPException(status_code=400, detail="Repair cost must be a valid non-negative number.")

    complaint = a.complaint
    if complaint.status == ComplaintStatus.CLOSED.value:
        raise HTTPException(status_code=400, detail="Cannot update a closed complaint.")

    if repair_image and repair_image.filename:
        a.repair_image_path = await save_validated_image(repair_image, subfolder="repairs")

    if diagnosis_notes.strip():
        a.diagnosis_notes = diagnosis_notes.strip()

    now = datetime.now(timezone.utc)
    prev_status = complaint.status
    complaint.status = target

    if target == "RESOLVED":
        a.status = "COMPLETED"
        a.completed_at = now
        complaint.resolved_at = now
        complaint.resolution_remarks = resolution_remarks.strip() or repair_description.strip() or "Repair completed."
        if complaint.computer:
            complaint.computer.status = "AVAILABLE"
            complaint.computer.last_status_source = "TECHNICIAN_RESOLVED"

        # Automatically log into Maintenance Logbook
        db.add(
            MaintenanceRecord(
                computer_id=complaint.computer_id,
                complaint_id=complaint.id,
                technician_id=a.technician_id,
                maintenance_type="CORRECTIVE",
                diagnosis=diagnosis_notes.strip() or a.diagnosis_notes or "Reported fault diagnosed.",
                repair_description=repair_description.strip() or complaint.resolution_remarks,
                replaced_components=replaced_components.strip() or None,
                repair_cost=cost_dec,
                repair_date=now.date(),
                status="COMPLETED",
                resolution_remarks=complaint.resolution_remarks,
            )
        )
    else:
        a.status = "ACCEPTED"
        if complaint.computer:
            complaint.computer.status = "UNDER_MAINTENANCE"
            complaint.computer.last_status_source = "TECHNICIAN_REPAIR"

    db.add(
        ComplaintHistory(
            complaint_id=complaint.id,
            previous_status=prev_status,
            new_status=target,
            updated_by_id=tech.id,
            remarks=resolution_remarks.strip() or diagnosis_notes.strip() or f"Technician updated progress to {target}.",
        )
    )
    create_notification(
        db,
        user_id=complaint.student_id,
        title=f"Repair Update: {complaint.reference_code}",
        message=(
            f"Your complaint is now {target}. "
            + ("Please verify the fix and submit your feedback." if target == "RESOLVED" else "")
        ).strip(),
        notification_type="COMPLAINT",
        related_entity_type="COMPLAINT",
        related_entity_id=complaint.id,
    )
    log_audit(
        db,
        user_id=tech.id,
        action="REPAIR_PROGRESS_UPDATED",
        entity_type="COMPLAINT",
        entity_id=complaint.reference_code,
        summary=f"Technician updated {complaint.reference_code} -> {target}",
        details={"cost": float(cost_dec), "replaced_components": replaced_components},
        ip_address=get_client_ip(request),
    )
    db.commit()

    ws_manager.broadcast_sync("complaint_updated", {"complaint_id": complaint.id, "status": target})
    if complaint.computer:
        ws_manager.broadcast_sync(
            "computer_updated",
            {"computer_id": complaint.computer.id, "computer_code": complaint.computer.computer_code, "status": complaint.computer.status, "laboratory_id": complaint.computer.laboratory_id},
        )
    return {"message": f"Repair progress updated to {target}.", "status": target}
