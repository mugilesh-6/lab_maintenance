from datetime import datetime, timezone

from app.models import (
    Announcement,
    AuditLog,
    Complaint,
    Computer,
    Feedback,
    Laboratory,
    MaintenanceRecord,
    Reservation,
    SparePart,
    TechnicianAssignment,
)
from app.services.intelligence import calculate_lab_health


def serialize_lab(db, lab: Laboratory) -> dict:
    health = calculate_lab_health(db, lab.id)
    return {
        "id": lab.id,
        "lab_code": lab.lab_code,
        "name": lab.name,
        "building": lab.building,
        "floor": lab.floor,
        "description": lab.description,
        "capacity": lab.capacity,
        "status": lab.status,
        "created_at": lab.created_at,
        "updated_at": lab.updated_at,
        "total_computers": health["total_computers"],
        "available_computers": health["available"],
        "occupied_computers": health["occupied"],
        "faulty_computers": health["faulty"],
        "maintenance_computers": health["under_maintenance"],
        "offline_computers": health["offline"],
        "health_score": health["score"],
        "health_category": health["category"],
    }


def serialize_computer(pc: Computer, active_complaints: int = 0, total_complaints: int = 0) -> dict:
    lab = pc.laboratory
    return {
        "id": pc.id,
        "computer_code": pc.computer_code,
        "name": pc.name,
        "laboratory_id": pc.laboratory_id,
        "laboratory_name": lab.name if lab else None,
        "laboratory_code": lab.lab_code if lab else None,
        "building": lab.building if lab else None,
        "floor": lab.floor if lab else None,
        "ip_address": pc.ip_address,
        "processor": pc.processor,
        "ram": pc.ram,
        "operating_system": pc.operating_system,
        "installation_date": pc.installation_date,
        "status": pc.status,
        "qr_token": pc.qr_token,
        "last_status_source": pc.last_status_source,
        "is_active": pc.is_active,
        "notes": pc.notes,
        "active_complaints": active_complaints,
        "total_complaints": total_complaints,
        "created_at": pc.created_at,
        "updated_at": pc.updated_at,
    }


def serialize_assignment(a: TechnicianAssignment) -> dict:
    return {
        "id": a.id,
        "complaint_id": a.complaint_id,
        "technician_id": a.technician_id,
        "technician_name": a.technician.full_name if a.technician else None,
        "assigned_by_id": a.assigned_by_id,
        "assigned_by_name": a.assigned_by.full_name if a.assigned_by else None,
        "status": a.status,
        "rejection_reason": a.rejection_reason,
        "diagnosis_notes": a.diagnosis_notes,
        "repair_image_path": a.repair_image_path,
        "assigned_at": a.assigned_at,
        "responded_at": a.responded_at,
        "completed_at": a.completed_at,
    }


def serialize_feedback(fb: Feedback) -> dict:
    return {
        "id": fb.id,
        "complaint_id": fb.complaint_id,
        "student_id": fb.student_id,
        "student_name": fb.student.full_name if fb.student else None,
        "technician_id": fb.technician_id,
        "technician_name": fb.technician.full_name if fb.technician else None,
        "rating": fb.rating,
        "comments": fb.comments,
        "issue_resolved": fb.issue_resolved,
        "created_at": fb.created_at,
    }


def serialize_complaint(c: Complaint, include_details: bool = False) -> dict:
    now = datetime.now(timezone.utc)
    active_assignment = next(
        (a for a in (c.assignments or []) if a.status in ("PENDING", "ACCEPTED", "COMPLETED")),
        None,
    )
    due = c.due_at
    if due and due.tzinfo is None:
        due = due.replace(tzinfo=timezone.utc)
    is_overdue = (
        c.status not in ("RESOLVED", "CLOSED", "REJECTED") and due is not None and due < now
    )
    pc = c.computer
    lab = pc.laboratory if pc else None

    data = {
        "id": c.id,
        "reference_code": c.reference_code,
        "student_id": c.student_id,
        "student_name": c.student.full_name if c.student else None,
        "computer_id": c.computer_id,
        "computer_code": pc.computer_code if pc else None,
        "laboratory_id": lab.id if lab else None,
        "laboratory_name": lab.name if lab else None,
        "category": c.category,
        "title": c.title,
        "description": c.description,
        "severity": c.severity,
        "status": c.status,
        "image_path": c.image_path,
        "resolution_remarks": c.resolution_remarks,
        "reopen_reason": c.reopen_reason,
        "reported_via_qr": c.reported_via_qr,
        "due_at": c.due_at,
        "is_escalated": c.is_escalated,
        "escalated_at": c.escalated_at,
        "escalation_level": c.escalation_level,
        "escalation_note": c.escalation_note,
        "verified_at": c.verified_at,
        "resolved_at": c.resolved_at,
        "closed_at": c.closed_at,
        "created_at": c.created_at,
        "updated_at": c.updated_at,
        "is_overdue": is_overdue,
        "current_technician_id": active_assignment.technician_id if active_assignment else None,
        "current_technician_name": (
            active_assignment.technician.full_name
            if active_assignment and active_assignment.technician
            else None
        ),
        "history": [],
        "assignments": [],
        "feedback": serialize_feedback(c.feedback) if c.feedback else None,
    }
    if include_details:
        data["history"] = [
            {
                "id": h.id,
                "previous_status": h.previous_status,
                "new_status": h.new_status,
                "updated_by_id": h.updated_by_id,
                "updated_by_name": h.updated_by.full_name if h.updated_by else None,
                "remarks": h.remarks,
                "is_escalation": h.is_escalation,
                "created_at": h.created_at,
            }
            for h in (c.history or [])
        ]
        data["assignments"] = [serialize_assignment(a) for a in (c.assignments or [])]
    return data


def serialize_maintenance(m: MaintenanceRecord) -> dict:
    pc = m.computer
    lab = pc.laboratory if pc else None
    return {
        "id": m.id,
        "computer_id": m.computer_id,
        "computer_code": pc.computer_code if pc else None,
        "laboratory_name": lab.name if lab else None,
        "complaint_id": m.complaint_id,
        "complaint_reference": m.complaint.reference_code if m.complaint else None,
        "technician_id": m.technician_id,
        "technician_name": m.technician.full_name if m.technician else None,
        "maintenance_type": m.maintenance_type,
        "diagnosis": m.diagnosis,
        "repair_description": m.repair_description,
        "replaced_components": m.replaced_components,
        "repair_cost": float(m.repair_cost or 0),
        "repair_date": m.repair_date,
        "next_scheduled_date": m.next_scheduled_date,
        "status": m.status,
        "resolution_remarks": m.resolution_remarks,
        "created_at": m.created_at,
    }


def serialize_spare_part(p: SparePart) -> dict:
    return {
        "id": p.id,
        "part_code": p.part_code,
        "name": p.name,
        "category": p.category,
        "quantity": p.quantity,
        "min_threshold": p.min_threshold,
        "unit_cost": float(p.unit_cost or 0),
        "supplier": p.supplier,
        "last_restocked_at": p.last_restocked_at,
        "notes": p.notes,
        "is_low_stock": p.quantity <= p.min_threshold,
        "updated_at": p.updated_at,
    }


def serialize_reservation(r: Reservation) -> dict:
    pc = r.computer
    lab = pc.laboratory if pc else None
    return {
        "id": r.id,
        "reservation_code": r.reservation_code,
        "student_id": r.student_id,
        "student_name": r.student.full_name if r.student else None,
        "computer_id": r.computer_id,
        "computer_code": pc.computer_code if pc else None,
        "laboratory_id": lab.id if lab else None,
        "laboratory_name": lab.name if lab else None,
        "reservation_date": r.reservation_date,
        "start_time": r.start_time,
        "end_time": r.end_time,
        "start_at": r.start_at,
        "end_at": r.end_at,
        "purpose": r.purpose,
        "status": r.status,
        "cancellation_reason": r.cancellation_reason,
        "cancelled_at": r.cancelled_at,
        "created_at": r.created_at,
    }


def serialize_announcement(a: Announcement) -> dict:
    return {
        "id": a.id,
        "title": a.title,
        "content": a.content,
        "category": a.category,
        "status": a.status,
        "target_role": a.target_role,
        "laboratory_id": a.laboratory_id,
        "laboratory_name": a.laboratory.name if a.laboratory else None,
        "scheduled_for": a.scheduled_for,
        "expires_at": a.expires_at,
        "created_by_id": a.created_by_id,
        "created_by_name": a.created_by.full_name if a.created_by else None,
        "created_at": a.created_at,
        "updated_at": a.updated_at,
    }


def serialize_audit(entry: AuditLog) -> dict:
    return {
        "id": entry.id,
        "user_id": entry.user_id,
        "user_name": entry.user.full_name if entry.user else "System",
        "action": entry.action,
        "entity_type": entry.entity_type,
        "entity_id": entry.entity_id,
        "summary": entry.summary,
        "details": entry.details,
        "ip_address": entry.ip_address,
        "created_at": entry.created_at,
    }
