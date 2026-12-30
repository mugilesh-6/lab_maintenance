"""Initial administrator bootstrap & idempotent demo dataset loader for PostgreSQL."""
import logging
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database.session import SessionLocal
from app.models import (
    Announcement,
    AuditLog,
    Complaint,
    ComplaintHistory,
    Computer,
    Feedback,
    Laboratory,
    MaintenanceRecord,
    Notification,
    Reservation,
    SparePart,
    TechnicianAssignment,
    User,
    UserRole,
)
from app.services.intelligence import compute_sla_due_at
from app.utils.security import generate_qr_token, hash_password

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("labpulse.init_db")


def _ensure_user(
    db: Session,
    *,
    full_name: str,
    email: str,
    phone: str,
    password: str,
    role: str,
    department: str | None = None,
    identifier_code: str | None = None,
    specialization: str | None = None,
) -> User:
    existing = db.scalar(select(User).where(User.email == email.lower()))
    if existing:
        return existing
    user = User(
        full_name=full_name,
        email=email.lower(),
        phone=phone,
        password_hash=hash_password(password),
        role=role,
        department=department,
        identifier_code=identifier_code,
        specialization=specialization,
        is_active=True,
    )
    db.add(user)
    db.flush()
    return user


def init_database() -> None:
    db = SessionLocal()
    try:
        admin = _ensure_user(
            db,
            full_name=settings.INITIAL_ADMIN_NAME,
            email=settings.INITIAL_ADMIN_EMAIL,
            phone=settings.INITIAL_ADMIN_PHONE,
            password=settings.INITIAL_ADMIN_PASSWORD,
            role=UserRole.ADMIN.value,
            department="Campus IT Directorate",
            identifier_code="ADM-001",
        )
        db.commit()
        logger.info("Initial administrator verified: %s", admin.email)

        if not settings.SEED_DEMO_DATA:
            return

        # Check if labs already seeded (idempotent)
        existing_lab = db.scalar(select(Laboratory).limit(1))
        if existing_lab:
            logger.info("Demo data already exists — skipping seed.")
            return

        logger.info("Seeding realistic LabPulse campus data into PostgreSQL...")
        now = datetime.now(timezone.utc)
        today = now.date()

        # Users across all four roles
        assistant = _ensure_user(
            db,
            full_name="Maya Lin",
            email="assistant@labpulse.edu",
            phone="+15550001010",
            password="LabUser@123",
            role=UserRole.LAB_ASSISTANT.value,
            department="Computer Science",
            identifier_code="AST-104",
        )
        tech1 = _ensure_user(
            db,
            full_name="Marcus Vance",
            email="tech1@labpulse.edu",
            phone="+15550001020",
            password="LabUser@123",
            role=UserRole.TECHNICIAN.value,
            department="Hardware Support",
            identifier_code="TEC-201",
            specialization="Motherboards, Power Supplies & Displays",
        )
        tech2 = _ensure_user(
            db,
            full_name="Priya Nair",
            email="tech2@labpulse.edu",
            phone="+15550001021",
            password="LabUser@123",
            role=UserRole.TECHNICIAN.value,
            department="Systems & Networking",
            identifier_code="TEC-202",
            specialization="LAN, OS Imaging & Dev Toolchains",
        )
        student1 = _ensure_user(
            db,
            full_name="Aarav Mehta",
            email="student@labpulse.edu",
            phone="+15550001030",
            password="LabUser@123",
            role=UserRole.STUDENT.value,
            department="Computer Science",
            identifier_code="CS24B1012",
        )
        student2 = _ensure_user(
            db,
            full_name="Sophia Carter",
            email="sophia@labpulse.edu",
            phone="+15550001031",
            password="LabUser@123",
            role=UserRole.STUDENT.value,
            department="Data Science",
            identifier_code="DS24B042",
        )

        # Laboratories
        labs_data = [
            ("CS-LAB-A", "Algorithms & Systems Lab", "Turing Block", "2nd Floor", 24, "Primary undergraduate programming and Linux systems laboratory."),
            ("AI-LAB-B", "AI & Data Science Studio", "Ramanujan Hall", "3rd Floor", 18, "High-memory workstations configured for Python, ML, and analytics."),
            ("NET-LAB-C", "Networking & Security Lab", "Turing Block", "4th Floor", 16, "Isolated VLAN lab equipped for packet analysis and cybersecurity drills."),
            ("CAD-LAB-D", "Digital Design & Graphics Lab", "Engineering Annex", "1st Floor", 14, "Dual-display systems for CAD modeling and visualization coursework."),
        ]
        labs: list[Laboratory] = []
        for code, name, bldg, floor, cap, desc in labs_data:
            lab = Laboratory(
                lab_code=code, name=name, building=bldg, floor=floor,
                capacity=cap, description=desc, status="ACTIVE"
            )
            db.add(lab)
            labs.append(lab)
        db.flush()

        # Computers (24 total distributed across 4 labs with realistic statuses)
        pc_specs = [
            ("Intel Core i7-13700", "32 GB DDR5", "Ubuntu 24.04 / Windows 11"),
            ("Intel Core i5-13500", "16 GB DDR4", "Windows 11 Pro"),
            ("AMD Ryzen 7 7700", "32 GB DDR5", "Ubuntu 24.04 LTS"),
            ("Intel Core i7-12700", "16 GB DDR4", "Windows 11 Education"),
        ]
        computers: list[Computer] = []
        status_matrix = [
            # Lab 0 (8 PCs)
            "AVAILABLE", "AVAILABLE", "OCCUPIED", "FAULTY",
            "AVAILABLE", "UNDER_MAINTENANCE", "AVAILABLE", "OFFLINE",
            # Lab 1 (6 PCs)
            "AVAILABLE", "OCCUPIED", "AVAILABLE", "FAULTY", "AVAILABLE", "AVAILABLE",
            # Lab 2 (6 PCs)
            "AVAILABLE", "AVAILABLE", "AVAILABLE", "UNDER_MAINTENANCE", "OCCUPIED", "AVAILABLE",
            # Lab 3 (4 PCs)
            "AVAILABLE", "AVAILABLE", "AVAILABLE", "OFFLINE",
        ]
        lab_counts = [8, 6, 6, 4]
        idx = 0
        for lab_i, count in enumerate(lab_counts):
            lab = labs[lab_i]
            for j in range(1, count + 1):
                cpu, ram, os_name = pc_specs[lab_i]
                st = status_matrix[idx]
                code = f"{lab.lab_code.replace('-LAB', '')}-PC{j:02d}"
                pc = Computer(
                    computer_code=code,
                    name=f"{lab.name.split()[0]} Workstation {j:02d}",
                    laboratory_id=lab.id,
                    ip_address=f"10.24.{lab_i + 1}.{10 + j}",
                    processor=cpu,
                    ram=ram,
                    operating_system=os_name,
                    installation_date=date(2024, 7, 15 + (j % 12)),
                    status=st,
                    qr_token=generate_qr_token(),
                    last_status_source="ADMIN_INITIAL" if st == "AVAILABLE" else "LAB_SEED_AUDIT",
                    is_active=True,
                )
                db.add(pc)
                computers.append(pc)
                idx += 1
        db.flush()

        # Spare Parts Inventory
        parts = [
            ("SP-KBD-01", "Mechanical USB Keyboard", "Peripherals", 14, 5, Decimal("24.50"), "CampusTech Supplies"),
            ("SP-MSE-02", "Optical Wired Mouse", "Peripherals", 4, 6, Decimal("11.00"), "CampusTech Supplies"),
            ("SP-RAM-16", "16GB DDR4-3200 DIMM", "Memory", 8, 3, Decimal("42.00"), "MicroCore Hardware"),
            ("SP-PSU-500", "500W 80+ Bronze PSU", "Power", 2, 4, Decimal("54.00"), "MicroCore Hardware"),
            ("SP-CAB-CAT6", "Cat6 Patch Cable (3m)", "Networking", 25, 10, Decimal("4.75"), "NetLink Corp"),
            ("SP-SSD-512", "512GB NVMe M.2 SSD", "Storage", 6, 3, Decimal("39.00"), "FlashDrive Hub"),
        ]
        for pcode, pname, cat, qty, thresh, cost, sup in parts:
            db.add(
                SparePart(
                    part_code=pcode, name=pname, category=cat, quantity=qty,
                    min_threshold=thresh, unit_cost=cost, supplier=sup,
                    last_restocked_at=today - timedelta(days=18),
                )
            )

        # Complaints (active, escalated, resolved with feedback, recurring on PC04)
        c1 = Complaint(
            reference_code="CMP-2026-A101",
            student_id=student1.id,
            computer_id=computers[3].id,  # CS-A-PC04 FAULTY
            category="MONITOR",
            title="Display flickers and drops to black intermittently",
            description="After about 5 minutes of compiling code, the 24-inch monitor flickers rapidly and loses HDMI signal until re-plugged.",
            severity="CRITICAL",
            status="ASSIGNED",
            reported_via_qr=True,
            due_at=now - timedelta(hours=2),  # overdue to demonstrate escalation
            is_escalated=True,
            escalated_at=now - timedelta(minutes=45),
            escalation_level=1,
            escalation_note="Automatically escalated after breaching CRITICAL SLA deadline.",
            verified_by_id=assistant.id,
            verified_at=now - timedelta(hours=5),
            created_at=now - timedelta(hours=7),
        )
        c2 = Complaint(
            reference_code="CMP-2026-A102",
            student_id=student2.id,
            computer_id=computers[5].id,  # CS-A-PC06 UNDER_MAINTENANCE
            category="CPU",
            title="System shuts down under heavy load",
            description="Thermal fan ramps up loudly and workstation powers off during Docker container builds.",
            severity="HIGH",
            status="IN_PROGRESS",
            reported_via_qr=False,
            due_at=now + timedelta(hours=6),
            verified_by_id=assistant.id,
            verified_at=now - timedelta(hours=3),
            created_at=now - timedelta(hours=4),
        )
        c3 = Complaint(
            reference_code="CMP-2026-A103",
            student_id=student1.id,
            computer_id=computers[11].id,  # AI-B-PC04 FAULTY
            category="NETWORK",
            title="Ethernet link disconnects repeatedly",
            description="Network adapter drops DHCP lease every 10 minutes making SSH and package installs fail.",
            severity="MEDIUM",
            status="REPORTED",
            reported_via_qr=True,
            due_at=compute_sla_due_at("MEDIUM", now - timedelta(hours=1)),
            created_at=now - timedelta(hours=1),
        )
        c4 = Complaint(
            reference_code="CMP-2026-A098",
            student_id=student2.id,
            computer_id=computers[3].id,  # Recurring fault #2 on CS-A-PC04
            category="MONITOR",
            title="Loose HDMI display connector",
            description="Previous HDMI cable showed green static lines when touched.",
            severity="LOW",
            status="CLOSED",
            reported_via_qr=True,
            due_at=now - timedelta(days=10),
            resolution_remarks="Replaced HDMI cable and tested color output for 30 minutes.",
            verified_by_id=assistant.id,
            verified_at=now - timedelta(days=12),
            resolved_at=now - timedelta(days=11),
            closed_at=now - timedelta(days=11),
            created_at=now - timedelta(days=13),
        )
        c5 = Complaint(
            reference_code="CMP-2026-A099",
            student_id=student1.id,
            computer_id=computers[0].id,
            category="KEYBOARD",
            title="Spacebar key unresponsive",
            description="Spacebar sticks on the left hinge and misses keystrokes during exams.",
            severity="LOW",
            status="RESOLVED",
            reported_via_qr=False,
            due_at=now - timedelta(days=2),
            resolution_remarks="Replaced mechanical USB keyboard with unit from spare inventory.",
            verified_by_id=assistant.id,
            verified_at=now - timedelta(days=4),
            resolved_at=now - timedelta(days=2),
            created_at=now - timedelta(days=5),
        )
        c6 = Complaint(
            reference_code="CMP-2026-A100",
            student_id=student2.id,
            computer_id=computers[17].id,  # NET-C-PC04 UNDER_MAINTENANCE
            category="OPERATING_SYSTEM",
            title="Dual-boot GRUB menu hangs on kernel load",
            description="Ubuntu kernel 6.8 freezes immediately after GRUB selection.",
            severity="HIGH",
            status="WAITING_FOR_PARTS",
            reported_via_qr=False,
            due_at=now + timedelta(hours=4),
            verified_by_id=assistant.id,
            verified_at=now - timedelta(days=1),
            created_at=now - timedelta(days=2),
        )
        db.add_all([c1, c2, c3, c4, c5, c6])
        db.flush()

        # History records
        db.add_all([
            ComplaintHistory(complaint_id=c1.id, previous_status=None, new_status="REPORTED", updated_by_id=student1.id, remarks="Submitted via QR scan."),
            ComplaintHistory(complaint_id=c1.id, previous_status="REPORTED", new_status="VERIFIED", updated_by_id=assistant.id, remarks="Confirmed intermittent HDMI drop."),
            ComplaintHistory(complaint_id=c1.id, previous_status="VERIFIED", new_status="ASSIGNED", updated_by_id=assistant.id, remarks="Assigned to Marcus Vance."),
            ComplaintHistory(complaint_id=c1.id, previous_status="ASSIGNED", new_status="ASSIGNED", updated_by_id=admin.id, remarks=c1.escalation_note, is_escalation=True),
            ComplaintHistory(complaint_id=c2.id, previous_status=None, new_status="REPORTED", updated_by_id=student2.id, remarks="Reported thermal shutdown."),
            ComplaintHistory(complaint_id=c2.id, previous_status="REPORTED", new_status="IN_PROGRESS", updated_by_id=tech1.id, remarks="Replacing dried thermal paste & inspecting PSU fan."),
            ComplaintHistory(complaint_id=c3.id, previous_status=None, new_status="REPORTED", updated_by_id=student1.id, remarks="Submitted via QR code sticker."),
            ComplaintHistory(complaint_id=c4.id, previous_status="REPORTED", new_status="CLOSED", updated_by_id=tech1.id, remarks="Replaced HDMI cable."),
            ComplaintHistory(complaint_id=c5.id, previous_status="ASSIGNED", new_status="RESOLVED", updated_by_id=tech1.id, remarks="Keyboard swapped with spare SP-KBD-01."),
            ComplaintHistory(complaint_id=c6.id, previous_status="IN_PROGRESS", new_status="WAITING_FOR_PARTS", updated_by_id=tech2.id, remarks="Awaiting replacement NVMe SSD diagnostics."),
        ])

        # Technician assignments
        db.add_all([
            TechnicianAssignment(complaint_id=c1.id, technician_id=tech1.id, assigned_by_id=assistant.id, status="PENDING"),
            TechnicianAssignment(complaint_id=c2.id, technician_id=tech1.id, assigned_by_id=assistant.id, status="ACCEPTED", diagnosis_notes="CPU spikes to 96C under load; fan bearing worn.", responded_at=now - timedelta(hours=3)),
            TechnicianAssignment(complaint_id=c4.id, technician_id=tech1.id, assigned_by_id=assistant.id, status="COMPLETED", diagnosis_notes="Faulty HDMI cable.", completed_at=now - timedelta(days=11)),
            TechnicianAssignment(complaint_id=c5.id, technician_id=tech1.id, assigned_by_id=assistant.id, status="COMPLETED", diagnosis_notes="Broken stabilizer bar.", completed_at=now - timedelta(days=2)),
            TechnicianAssignment(complaint_id=c6.id, technician_id=tech2.id, assigned_by_id=admin.id, status="ACCEPTED", diagnosis_notes="Suspected bad sectors on boot NVMe.", responded_at=now - timedelta(days=1)),
        ])

        # Maintenance records
        db.add_all([
            MaintenanceRecord(
                computer_id=computers[3].id, complaint_id=c4.id, technician_id=tech1.id,
                maintenance_type="CORRECTIVE", diagnosis="Damaged HDMI connector pins",
                repair_description="Swapped HDMI cable and secured display arm routing.",
                replaced_components="HDMI Cable", repair_cost=Decimal("14.00"),
                repair_date=today - timedelta(days=11), status="COMPLETED",
                resolution_remarks="Verified 1080p@60Hz stable signal."
            ),
            MaintenanceRecord(
                computer_id=computers[0].id, complaint_id=c5.id, technician_id=tech1.id,
                maintenance_type="CORRECTIVE", diagnosis="Mechanical keyboard switch failure",
                repair_description="Replaced faulty keyboard unit from spare inventory.",
                replaced_components="Mechanical USB Keyboard", repair_cost=Decimal("24.50"),
                repair_date=today - timedelta(days=2), status="COMPLETED",
                resolution_remarks="Tested all keys."
            ),
            MaintenanceRecord(
                computer_id=computers[8].id, technician_id=tech2.id,
                maintenance_type="PREVENTIVE", diagnosis="Scheduled quarterly inspection",
                repair_description="Applied OS security patches, updated Python/Node environments, cleaned dust filters.",
                replaced_components=None, repair_cost=Decimal("0.00"),
                repair_date=today - timedelta(days=15),
                next_scheduled_date=today + timedelta(days=75),
                status="COMPLETED", resolution_remarks="Passed baseline diagnostic checks."
            ),
            MaintenanceRecord(
                computer_id=computers[14].id, technician_id=tech2.id,
                maintenance_type="PREVENTIVE", diagnosis="Annual port & cabling check",
                repair_description="Re-crimped RJ45 keystone jack and verified gigabit throughput.",
                replaced_components="Cat6 Patch Cable", repair_cost=Decimal("4.75"),
                repair_date=today - timedelta(days=105),
                next_scheduled_date=today + timedelta(days=7),
                status="COMPLETED", resolution_remarks="Due for next quarterly review."
            ),
        ])

        # Feedback on closed complaint
        db.add(
            Feedback(
                complaint_id=c4.id, student_id=student2.id, technician_id=tech1.id,
                rating=5, comments="Fixed quickly and display was crystal clear afterwards.",
                issue_resolved=True,
            )
        )

        # Reservations (upcoming)
        tomorrow = today + timedelta(days=1)
        start_dt = datetime(tomorrow.year, tomorrow.month, tomorrow.day, 10, 0, tzinfo=timezone.utc)
        end_dt = datetime(tomorrow.year, tomorrow.month, tomorrow.day, 12, 0, tzinfo=timezone.utc)
        db.add_all([
            Reservation(
                reservation_code="RES-2026-B101",
                student_id=student1.id,
                computer_id=computers[0].id,
                reservation_date=tomorrow,
                start_time="10:00",
                end_time="12:00",
                start_at=start_dt,
                end_at=end_dt,
                purpose="Systems Programming Lab Assignment",
                status="CONFIRMED",
            ),
            Reservation(
                reservation_code="RES-2026-B102",
                student_id=student2.id,
                computer_id=computers[8].id,
                reservation_date=tomorrow,
                start_time="14:00",
                end_time="16:00",
                start_at=start_dt + timedelta(hours=4),
                end_at=end_dt + timedelta(hours=4),
                purpose="Data Visualization Capstone Prep",
                status="CONFIRMED",
            ),
        ])

        # Announcements
        db.add_all([
            Announcement(
                title="Quarterly Preventive Maintenance — Networking Lab",
                content="Networking & Security Lab (Turing Block, 4th Floor) will undergo scheduled firmware upgrades this Saturday from 09:00 to 13:00. Seat reservations during this window are paused.",
                category="MAINTENANCE", status="PUBLISHED", target_role="ALL",
                laboratory_id=labs[2].id, created_by_id=admin.id,
            ),
            Announcement(
                title="QR Fault Reporting Rollout Complete",
                content="Every workstation now carries a verified LabPulse QR sticker on the monitor bezel. Scan it directly with any mobile camera to open a pre-filled fault report.",
                category="GENERAL", status="PUBLISHED", target_role="STUDENT",
                created_by_id=assistant.id,
            ),
            Announcement(
                title="Low Stock Notice: 500W Power Supplies",
                content="PSU inventory has dropped below threshold (2 remaining). Technicians should verify replacement needs with procurement before opening additional orders.",
                category="URGENT", status="PUBLISHED", target_role="TECHNICIAN",
                created_by_id=admin.id,
            ),
        ])

        # Notifications
        db.add_all([
            Notification(
                user_id=admin.id,
                title="SLA Escalation: CMP-2026-A101",
                message="CRITICAL complaint on CS-A-PC04 exceeded its 4-hour SLA deadline.",
                notification_type="ESCALATION", related_entity_type="COMPLAINT", related_entity_id=c1.id,
            ),
            Notification(
                user_id=tech1.id,
                title="New Assignment: CMP-2026-A101",
                message="Maya Lin assigned a CRITICAL monitor issue on CS-A-PC04.",
                notification_type="ASSIGNMENT", related_entity_type="COMPLAINT", related_entity_id=c1.id,
            ),
            Notification(
                user_id=student1.id,
                title="Repair Resolved: CMP-2026-A099",
                message="Your keyboard issue on CS-A-PC01 is marked resolved. Please verify and share feedback.",
                notification_type="COMPLAINT", related_entity_type="COMPLAINT", related_entity_id=c5.id,
            ),
        ])

        # Initial Audit Log
        db.add(
            AuditLog(
                user_id=admin.id,
                action="SYSTEM_SEEDED",
                entity_type="SYSTEM",
                entity_id="bootstrap",
                summary="Initialized LabPulse database with 4 laboratories, 24 workstations, and starter records.",
            )
        )

        db.commit()
        logger.info("Demo dataset seeded successfully.")
    except Exception as exc:
        db.rollback()
        logger.exception("Failed to initialize database: %s", exc)
        raise
    finally:
        db.close()


if __name__ == "__main__":
    init_database()
