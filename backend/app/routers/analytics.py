from datetime import datetime, timedelta, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.database.session import get_db
from app.models import (
    ACTIVE_COMPLAINT_STATUSES,
    AuditLog,
    Complaint,
    Computer,
    Feedback,
    Laboratory,
    MaintenanceRecord,
    Reservation,
    TechnicianAssignment,
    User,
    UserRole,
)
from app.schemas import AuditLogOut
from app.services.intelligence import (
    calculate_lab_health,
    expire_stale_reservations,
    get_maintenance_recommendations,
    get_recurring_faults,
)
from app.services.serializers import (
    serialize_audit,
    serialize_complaint,
    serialize_maintenance,
)
from app.utils.deps import get_current_user, require_roles

router = APIRouter(prefix="/analytics", tags=["Analytics & Dashboard"])


@router.get("/dashboard")
def dashboard_summary(
    laboratory_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    expire_stale_reservations(db)
    health = calculate_lab_health(db, laboratory_id=laboratory_id)

    comp_base = select(func.count(Complaint.id))
    if laboratory_id is not None:
        comp_base = comp_base.join(Computer, Computer.id == Complaint.computer_id).where(
            Computer.laboratory_id == laboratory_id
        )

    total_complaints = db.scalar(comp_base) or 0
    pending_complaints = db.scalar(
        comp_base.where(Complaint.status.in_(ACTIVE_COMPLAINT_STATUSES))
    ) or 0
    resolved_complaints = db.scalar(
        comp_base.where(Complaint.status.in_(["RESOLVED", "CLOSED"]))
    ) or 0
    escalated_complaints = db.scalar(
        comp_base.where(
            Complaint.status.in_(ACTIVE_COMPLAINT_STATUSES),
            Complaint.is_escalated.is_(True),
        )
    ) or 0

    res_stmt = select(func.count(Reservation.id)).where(Reservation.status.in_(["CONFIRMED", "ACTIVE"]))
    if laboratory_id is not None:
        res_stmt = res_stmt.join(Computer, Computer.id == Reservation.computer_id).where(
            Computer.laboratory_id == laboratory_id
        )
    active_reservations = db.scalar(res_stmt) or 0

    pending_assignments = db.scalar(
        select(func.count(TechnicianAssignment.id)).where(TechnicianAssignment.status == "PENDING")
    ) or 0

    # Student-specific personal metrics
    my_complaints = 0
    my_reservations = 0
    if current_user.role == UserRole.STUDENT.value:
        my_complaints = db.scalar(
            select(func.count(Complaint.id)).where(Complaint.student_id == current_user.id)
        ) or 0
        my_reservations = db.scalar(
            select(func.count(Reservation.id)).where(
                Reservation.student_id == current_user.id,
                Reservation.status.in_(["CONFIRMED", "ACTIVE"]),
            )
        ) or 0

    # Recent complaints
    rc_stmt = select(Complaint).options(
        joinedload(Complaint.student),
        joinedload(Complaint.computer).joinedload(Computer.laboratory),
        joinedload(Complaint.assignments).joinedload(TechnicianAssignment.technician),
    )
    if current_user.role == UserRole.STUDENT.value:
        rc_stmt = rc_stmt.where(Complaint.student_id == current_user.id)
    elif current_user.role == UserRole.TECHNICIAN.value:
        sub = select(TechnicianAssignment.complaint_id).where(
            TechnicianAssignment.technician_id == current_user.id
        )
        rc_stmt = rc_stmt.where(Complaint.id.in_(sub))
    elif laboratory_id is not None:
        rc_stmt = rc_stmt.join(Computer, Computer.id == Complaint.computer_id).where(
            Computer.laboratory_id == laboratory_id
        )
    recent_complaints = db.scalars(rc_stmt.order_by(Complaint.created_at.desc()).limit(6)).unique().all()

    # Recent maintenance
    rm_stmt = select(MaintenanceRecord).options(
        joinedload(MaintenanceRecord.computer).joinedload(Computer.laboratory),
        joinedload(MaintenanceRecord.technician),
        joinedload(MaintenanceRecord.complaint),
    )
    if laboratory_id is not None:
        rm_stmt = rm_stmt.join(Computer, Computer.id == MaintenanceRecord.computer_id).where(
            Computer.laboratory_id == laboratory_id
        )
    recent_maintenance = db.scalars(rm_stmt.order_by(MaintenanceRecord.created_at.desc()).limit(5)).all()

    # 7-day complaint trend
    today = datetime.now(timezone.utc).date()
    trends = []
    for offset in range(6, -1, -1):
        day = today - timedelta(days=offset)
        day_start = datetime(day.year, day.month, day.day, tzinfo=timezone.utc)
        day_end = day_start + timedelta(days=1)
        reported = db.scalar(
            select(func.count(Complaint.id)).where(
                Complaint.created_at >= day_start, Complaint.created_at < day_end
            )
        ) or 0
        resolved = db.scalar(
            select(func.count(Complaint.id)).where(
                Complaint.resolved_at >= day_start, Complaint.resolved_at < day_end
            )
        ) or 0
        trends.append({"date": day.strftime("%b %d"), "reported": int(reported), "resolved": int(resolved)})

    # Category breakdown
    cat_rows = db.execute(
        select(Complaint.category, func.count(Complaint.id))
        .group_by(Complaint.category)
        .order_by(func.count(Complaint.id).desc())
    ).all()
    categories = [{"category": c.replace("_", " ").title(), "count": int(n)} for c, n in cat_rows]

    avg_rating = db.scalar(select(func.avg(Feedback.rating))) or 0.0
    total_labs = db.scalar(select(func.count(Laboratory.id)).where(Laboratory.status == "ACTIVE")) or 0

    return {
        "health": health,
        "status_source_notice": (
            "Computer statuses reflect user-reported faults and administrator/technician updates "
            "stored in PostgreSQL (not automated hardware telemetry)."
        ),
        "totals": {
            "total_labs": int(total_labs),
            "total_computers": health["total_computers"],
            "available_computers": health["available"],
            "occupied_computers": health["occupied"],
            "faulty_computers": health["faulty"],
            "under_maintenance": health["under_maintenance"],
            "offline_computers": health["offline"],
            "total_complaints": int(total_complaints),
            "pending_complaints": int(pending_complaints),
            "resolved_complaints": int(resolved_complaints),
            "escalated_complaints": int(escalated_complaints),
            "active_reservations": int(active_reservations),
            "pending_assignments": int(pending_assignments),
            "my_complaints": int(my_complaints),
            "my_reservations": int(my_reservations),
            "avg_feedback_rating": round(float(avg_rating), 2),
        },
        "trends": trends,
        "categories": categories,
        "recent_complaints": [serialize_complaint(c) for c in recent_complaints],
        "recent_maintenance": [serialize_maintenance(m) for m in recent_maintenance],
    }


@router.get("/overview")
def analytics_overview(
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.LAB_ASSISTANT, UserRole.TECHNICIAN)),
    db: Session = Depends(get_db),
):
    labs = db.scalars(select(Laboratory).order_by(Laboratory.lab_code)).all()
    lab_health = [
        {"lab_id": lab.id, "lab_code": lab.lab_code, "lab_name": lab.name, **calculate_lab_health(db, lab.id)}
        for lab in labs
    ]

    techs = db.scalars(select(User).where(User.role == UserRole.TECHNICIAN.value)).all()
    tech_stats = []
    for t in techs:
        assigned = db.scalar(
            select(func.count(TechnicianAssignment.id)).where(
                TechnicianAssignment.technician_id == t.id,
                TechnicianAssignment.status.in_(["PENDING", "ACCEPTED"]),
            )
        ) or 0
        completed = db.scalar(
            select(func.count(TechnicianAssignment.id)).where(
                TechnicianAssignment.technician_id == t.id,
                TechnicianAssignment.status == "COMPLETED",
            )
        ) or 0
        avg_r = db.scalar(
            select(func.avg(Feedback.rating)).where(Feedback.technician_id == t.id)
        ) or 0.0
        cost = db.scalar(
            select(func.coalesce(func.sum(MaintenanceRecord.repair_cost), 0)).where(
                MaintenanceRecord.technician_id == t.id
            )
        ) or 0
        tech_stats.append(
            {
                "technician_id": t.id,
                "name": t.full_name,
                "active_assignments": int(assigned),
                "completed_repairs": int(completed),
                "avg_rating": round(float(avg_r), 2),
                "total_repair_cost": float(cost),
            }
        )

    sev_rows = db.execute(select(Complaint.severity, func.count(Complaint.id)).group_by(Complaint.severity)).all()
    severity_breakdown = [{"severity": s, "count": int(n)} for s, n in sev_rows]

    return {
        "lab_health": lab_health,
        "technician_performance": tech_stats,
        "severity_breakdown": severity_breakdown,
        "recurring_faults": get_recurring_faults(db, threshold=2),
        "recommendations": get_maintenance_recommendations(db),
    }


@router.get("/audit-logs", response_model=List[AuditLogOut])
def get_audit_logs(
    action: Optional[str] = Query(default=None),
    entity_type: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    _: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    stmt = select(AuditLog).options(joinedload(AuditLog.user))
    if action:
        stmt = stmt.where(AuditLog.action.ilike(f"%{action.strip()}%"))
    if entity_type:
        stmt = stmt.where(AuditLog.entity_type == entity_type.upper())
    rows = db.scalars(stmt.order_by(AuditLog.created_at.desc()).limit(limit)).all()
    return [AuditLogOut(**serialize_audit(r)) for r in rows]
