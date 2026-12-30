import csv
import io
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.database.session import get_db
from app.models import (
    Complaint,
    Computer,
    Laboratory,
    MaintenanceRecord,
    Reservation,
    TechnicianAssignment,
    User,
    UserRole,
)
from app.services.intelligence import calculate_lab_health
from app.utils.deps import require_roles

router = APIRouter(prefix="/reports", tags=["Reports (CSV Export)"])


def _csv_response(filename: str, headers: list[str], rows: list[list]):
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    writer.writerows(rows)
    buf.seek(0)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M")
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}_{stamp}.csv"'},
    )


@router.get("/export/{report_type}")
def export_csv_report(
    report_type: str,
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.LAB_ASSISTANT, UserRole.TECHNICIAN)),
    db: Session = Depends(get_db),
):
    rtype = report_type.lower()

    if rtype == "computers":
        rows = db.scalars(
            select(Computer).options(joinedload(Computer.laboratory)).order_by(Computer.computer_code)
        ).all()
        return _csv_response(
            "labpulse_computer_inventory",
            ["Computer ID", "Name", "Lab Code", "Lab Name", "IP Address", "Processor", "RAM", "OS", "Status", "Status Source", "Active"],
            [
                [
                    c.computer_code, c.name,
                    c.laboratory.lab_code if c.laboratory else "",
                    c.laboratory.name if c.laboratory else "",
                    c.ip_address or "", c.processor or "", c.ram or "",
                    c.operating_system or "", c.status, c.last_status_source, c.is_active,
                ]
                for c in rows
            ],
        )

    if rtype == "complaints":
        rows = db.scalars(
            select(Complaint)
            .options(joinedload(Complaint.student), joinedload(Complaint.computer))
            .order_by(Complaint.created_at.desc())
        ).all()
        return _csv_response(
            "labpulse_fault_reports",
            ["Reference", "Computer", "Student", "Category", "Severity", "Status", "Escalated", "Via QR", "Created At", "Resolved At", "Title"],
            [
                [
                    c.reference_code,
                    c.computer.computer_code if c.computer else "",
                    c.student.full_name if c.student else "",
                    c.category, c.severity, c.status, c.is_escalated, c.reported_via_qr,
                    c.created_at.isoformat(), c.resolved_at.isoformat() if c.resolved_at else "",
                    c.title,
                ]
                for c in rows
            ],
        )

    if rtype == "maintenance":
        rows = db.scalars(
            select(MaintenanceRecord)
            .options(joinedload(MaintenanceRecord.computer), joinedload(MaintenanceRecord.technician))
            .order_by(MaintenanceRecord.repair_date.desc())
        ).all()
        return _csv_response(
            "labpulse_maintenance_history",
            ["ID", "Computer", "Type", "Technician", "Repair Date", "Diagnosis", "Replaced Components", "Cost", "Status"],
            [
                [
                    m.id,
                    m.computer.computer_code if m.computer else "",
                    m.maintenance_type,
                    m.technician.full_name if m.technician else "",
                    m.repair_date.isoformat(),
                    m.diagnosis, m.replaced_components or "", f"{m.repair_cost:.2f}", m.status,
                ]
                for m in rows
            ],
        )

    if rtype == "technicians":
        techs = db.scalars(select(User).where(User.role == UserRole.TECHNICIAN.value)).all()
        data = []
        for t in techs:
            pending = db.scalar(
                select(func.count(TechnicianAssignment.id)).where(
                    TechnicianAssignment.technician_id == t.id, TechnicianAssignment.status == "PENDING"
                )
            ) or 0
            active = db.scalar(
                select(func.count(TechnicianAssignment.id)).where(
                    TechnicianAssignment.technician_id == t.id, TechnicianAssignment.status == "ACCEPTED"
                )
            ) or 0
            done = db.scalar(
                select(func.count(TechnicianAssignment.id)).where(
                    TechnicianAssignment.technician_id == t.id, TechnicianAssignment.status == "COMPLETED"
                )
            ) or 0
            data.append([t.full_name, t.email, t.specialization or "", t.is_active, pending, active, done])
        return _csv_response(
            "labpulse_technician_workload",
            ["Technician", "Email", "Specialization", "Active", "Pending", "In Progress", "Completed"],
            data,
        )

    if rtype == "reservations":
        rows = db.scalars(
            select(Reservation)
            .options(joinedload(Reservation.student), joinedload(Reservation.computer))
            .order_by(Reservation.start_at.desc())
        ).all()
        return _csv_response(
            "labpulse_reservation_history",
            ["Code", "Student", "Computer", "Date", "Start", "End", "Status", "Purpose"],
            [
                [
                    r.reservation_code,
                    r.student.full_name if r.student else "",
                    r.computer.computer_code if r.computer else "",
                    r.reservation_date.isoformat(), r.start_time, r.end_time,
                    r.status, r.purpose or "",
                ]
                for r in rows
            ],
        )

    if rtype == "availability":
        labs = db.scalars(select(Laboratory).order_by(Laboratory.lab_code)).all()
        data = []
        for lab in labs:
            h = calculate_lab_health(db, lab.id)
            data.append([
                lab.lab_code, lab.name, lab.building, lab.floor, lab.status,
                h["total_computers"], h["available"], h["occupied"],
                h["faulty"], h["under_maintenance"], h["offline"],
                f"{h['score']:.1f}%", h["category"],
            ])
        return _csv_response(
            "labpulse_laboratory_availability",
            ["Lab Code", "Name", "Building", "Floor", "Status", "Total PCs", "Available", "Occupied", "Faulty", "Maintenance", "Offline", "Health Score", "Category"],
            data,
        )

    raise HTTPException(
        status_code=400,
        detail="Invalid report type. Supported: computers, complaints, maintenance, technicians, reservations, availability.",
    )
