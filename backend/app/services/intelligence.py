"""Transparent rule-based operational intelligence for LabPulse.

All metrics and recommendations are deterministic and fully auditable — no black-box
or fabricated ML claims are made.
"""
from datetime import datetime, timedelta, timezone
from typing import Dict, List

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import (
    ACTIVE_COMPLAINT_STATUSES,
    Complaint,
    ComplaintHistory,
    Computer,
    Laboratory,
    MaintenanceRecord,
    Reservation,
    UserRole,
)
from app.services.audit import log_audit, notify_roles


def compute_sla_due_at(severity: str, base_time: datetime | None = None) -> datetime:
    now = base_time or datetime.now(timezone.utc)
    hours_map = {
        "LOW": settings.SLA_LOW_HOURS,
        "MEDIUM": settings.SLA_MEDIUM_HOURS,
        "HIGH": settings.SLA_HIGH_HOURS,
        "CRITICAL": settings.SLA_CRITICAL_HOURS,
    }
    return now + timedelta(hours=hours_map.get(severity, settings.SLA_MEDIUM_HOURS))


def categorize_health_score(score: float) -> str:
    if score >= 90:
        return "EXCELLENT"
    if score >= 75:
        return "GOOD"
    if score >= 55:
        return "NEEDS_ATTENTION"
    return "CRITICAL"


def calculate_lab_health(db: Session, laboratory_id: int | None = None) -> Dict:
    """Transparent formula:

    health_score = 100
        - (faulty_ratio * 45)
        - (maintenance_ratio * 20)
        - (offline_ratio * 15)
        - min(20, unresolved_complaints_per_10_pcs * 5)
    Clamped to [0, 100].
    """
    comp_stmt = select(Computer).where(Computer.is_active.is_(True))
    if laboratory_id is not None:
        comp_stmt = comp_stmt.where(Computer.laboratory_id == laboratory_id)
    computers = db.scalars(comp_stmt).all()
    total = len(computers)

    if total == 0:
        return {
            "score": 100.0,
            "category": "EXCELLENT",
            "total_computers": 0,
            "available": 0,
            "occupied": 0,
            "faulty": 0,
            "under_maintenance": 0,
            "offline": 0,
            "unresolved_complaints": 0,
            "formula": (
                "100 - (Faulty% * 0.45) - (Maintenance% * 0.20) - "
                "(Offline% * 0.15) - min(20, UnresolvedPer10PCs * 5)"
            ),
        }

    counts = {
        "AVAILABLE": 0,
        "OCCUPIED": 0,
        "FAULTY": 0,
        "UNDER_MAINTENANCE": 0,
        "OFFLINE": 0,
    }
    computer_ids = []
    for c in computers:
        counts[c.status] = counts.get(c.status, 0) + 1
        computer_ids.append(c.id)

    unresolved_count = db.scalar(
        select(func.count(Complaint.id)).where(
            Complaint.computer_id.in_(computer_ids),
            Complaint.status.in_(ACTIVE_COMPLAINT_STATUSES),
        )
    ) or 0

    faulty_pct = (counts["FAULTY"] / total) * 100.0
    maint_pct = (counts["UNDER_MAINTENANCE"] / total) * 100.0
    offline_pct = (counts["OFFLINE"] / total) * 100.0
    backlog_penalty = min(20.0, (unresolved_count / max(total / 10.0, 1.0)) * 5.0)

    raw_score = 100.0 - (faulty_pct * 0.45) - (maint_pct * 0.20) - (offline_pct * 0.15) - backlog_penalty
    score = round(max(0.0, min(100.0, raw_score)), 1)

    return {
        "score": score,
        "category": categorize_health_score(score),
        "total_computers": total,
        "available": counts["AVAILABLE"],
        "occupied": counts["OCCUPIED"],
        "faulty": counts["FAULTY"],
        "under_maintenance": counts["UNDER_MAINTENANCE"],
        "offline": counts["OFFLINE"],
        "unresolved_complaints": int(unresolved_count),
        "formula": (
            "100 - (Faulty% × 0.45) - (Maintenance% × 0.20) - "
            "(Offline% × 0.15) - min(20, UnresolvedPer10PCs × 5)"
        ),
    }


def expire_stale_reservations(db: Session) -> int:
    """Marks confirmed reservations past end_at as EXPIRED and activates current ones."""
    now = datetime.now(timezone.utc)
    updated = 0

    overdue = db.scalars(
        select(Reservation).where(
            Reservation.status.in_(["CONFIRMED", "ACTIVE"]),
            Reservation.end_at <= now,
        )
    ).all()
    for res in overdue:
        res.status = "COMPLETED" if res.status == "ACTIVE" else "EXPIRED"
        updated += 1

    starting = db.scalars(
        select(Reservation).where(
            Reservation.status == "CONFIRMED",
            Reservation.start_at <= now,
            Reservation.end_at > now,
        )
    ).all()
    for res in starting:
        res.status = "ACTIVE"
        updated += 1

    if updated:
        db.commit()
    return updated


def run_smart_escalation_check(db: Session, actor_user_id: int | None = None) -> List[Dict]:
    """Identify overdue active complaints, escalate them, record history, and notify admins."""
    now = datetime.now(timezone.utc)
    overdue = db.scalars(
        select(Complaint).where(
            Complaint.status.in_(ACTIVE_COMPLAINT_STATUSES),
            Complaint.due_at < now,
            Complaint.is_escalated.is_(False),
        )
    ).all()

    escalated_items: List[Dict] = []
    for c in overdue:
        c.is_escalated = True
        c.escalated_at = now
        c.escalation_level = (c.escalation_level or 0) + 1
        c.escalation_note = (
            f"Automatically escalated after breaching {c.severity} SLA deadline "
            f"({c.due_at.strftime('%Y-%m-%d %H:%M UTC')})."
        )
        # Use existing actor or original student as system recorder
        recorder_id = actor_user_id or c.student_id
        db.add(
            ComplaintHistory(
                complaint_id=c.id,
                previous_status=c.status,
                new_status=c.status,
                updated_by_id=recorder_id,
                remarks=c.escalation_note,
                is_escalation=True,
            )
        )
        notify_roles(
            db,
            roles=[UserRole.ADMIN.value, UserRole.LAB_ASSISTANT.value],
            title=f"SLA Escalation: {c.reference_code}",
            message=f"{c.severity} complaint '{c.title}' is overdue and has been escalated.",
            notification_type="ESCALATION",
            related_entity_type="COMPLAINT",
            related_entity_id=c.id,
        )
        log_audit(
            db,
            user_id=actor_user_id,
            action="COMPLAINT_ESCALATED",
            entity_type="COMPLAINT",
            entity_id=c.reference_code,
            summary=f"Auto-escalated overdue {c.severity} complaint {c.reference_code}",
        )
        escalated_items.append(
            {
                "id": c.id,
                "reference_code": c.reference_code,
                "severity": c.severity,
                "due_at": c.due_at.isoformat(),
            }
        )

    if escalated_items:
        db.commit()
    return escalated_items


def get_recurring_faults(db: Session, threshold: int = 2) -> List[Dict]:
    """Detect computers with repeated complaints (total >= threshold)."""
    rows = db.execute(
        select(
            Computer.id,
            Computer.computer_code,
            Computer.name,
            Computer.status,
            Laboratory.name.label("lab_name"),
            Laboratory.lab_code.label("lab_code"),
            func.count(Complaint.id).label("complaint_count"),
            func.max(Complaint.created_at).label("last_complaint_at"),
        )
        .join(Complaint, Complaint.computer_id == Computer.id)
        .join(Laboratory, Laboratory.id == Computer.laboratory_id)
        .group_by(Computer.id, Laboratory.name, Laboratory.lab_code)
        .having(func.count(Complaint.id) >= threshold)
        .order_by(func.count(Complaint.id).desc())
    ).all()

    results: List[Dict] = []
    for row in rows:
        categories = db.execute(
            select(Complaint.category, func.count(Complaint.id).label("cnt"))
            .where(Complaint.computer_id == row.id)
            .group_by(Complaint.category)
            .order_by(func.count(Complaint.id).desc())
        ).all()
        top_cat = categories[0][0] if categories else "OTHER"
        results.append(
            {
                "computer_id": row.id,
                "computer_code": row.computer_code,
                "computer_name": row.name,
                "status": row.status,
                "lab_name": row.lab_name,
                "lab_code": row.lab_code,
                "complaint_count": int(row.complaint_count),
                "top_category": top_cat,
                "category_breakdown": [{"category": c, "count": int(n)} for c, n in categories],
                "last_complaint_at": row.last_complaint_at.isoformat() if row.last_complaint_at else None,
                "needs_inspection": int(row.complaint_count) >= 3,
            }
        )
    return results


def get_maintenance_recommendations(db: Session) -> List[Dict]:
    """Deterministic, rule-based preventive maintenance recommendations."""
    recommendations: List[Dict] = []

    # Rule 1: Computers with >= 2 faults
    recurring = get_recurring_faults(db, threshold=2)
    for item in recurring:
        priority = "HIGH" if item["complaint_count"] >= 3 else "MEDIUM"
        recommendations.append(
            {
                "rule": "RECURRING_FAULTS",
                "priority": priority,
                "computer_id": item["computer_id"],
                "computer_code": item["computer_code"],
                "lab_name": item["lab_name"],
                "reason": (
                    f"{item['complaint_count']} total complaints recorded; most frequent category is "
                    f"{item['top_category']}."
                ),
                "recommended_action": (
                    f"Schedule full hardware/software diagnostic focused on {item['top_category']} "
                    f"and evaluate component replacement."
                ),
            }
        )

    # Rule 2: Frequently replaced components
    comp_rows = db.scalars(
        select(MaintenanceRecord.replaced_components).where(
            MaintenanceRecord.replaced_components.is_not(None),
            MaintenanceRecord.replaced_components != "",
        )
    ).all()
    part_counts: Dict[str, int] = {}
    for text_val in comp_rows:
        for part in [p.strip() for p in text_val.split(",") if p.strip()]:
            key = part.title()
            part_counts[key] = part_counts.get(key, 0) + 1
    for part, count in sorted(part_counts.items(), key=lambda x: x[1], reverse=True):
        if count >= 2:
            recommendations.append(
                {
                    "rule": "FREQUENT_COMPONENT_REPLACEMENT",
                    "priority": "MEDIUM",
                    "computer_id": None,
                    "computer_code": "INVENTORY",
                    "lab_name": "All Laboratories",
                    "reason": f"'{part}' has been replaced {count} times across maintenance logs.",
                    "recommended_action": f"Maintain buffer stock of '{part}' in spare-parts inventory.",
                }
            )

    # Rule 3: Preventive maintenance overdue / upcoming (no record in 90 days)
    cutoff = datetime.now(timezone.utc).date() - timedelta(days=90)
    active_pcs = db.scalars(
        select(Computer).where(Computer.is_active.is_(True), Computer.status == "AVAILABLE")
    ).all()
    for pc in active_pcs[:20]:
        last_maint = db.scalar(
            select(func.max(MaintenanceRecord.repair_date)).where(
                MaintenanceRecord.computer_id == pc.id
            )
        )
        if last_maint and last_maint < cutoff:
            recommendations.append(
                {
                    "rule": "PREVENTIVE_INTERVAL_DUE",
                    "priority": "LOW",
                    "computer_id": pc.id,
                    "computer_code": pc.computer_code,
                    "lab_name": pc.laboratory.name if pc.laboratory else "",
                    "reason": f"Last recorded maintenance was on {last_maint.isoformat()} (>90 days ago).",
                    "recommended_action": "Schedule routine dust cleaning, OS patching, and peripheral check.",
                }
            )

    return recommendations
