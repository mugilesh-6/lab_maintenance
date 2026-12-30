from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    Time,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class User(TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "role IN ('STUDENT', 'LAB_ASSISTANT', 'TECHNICIAN', 'ADMIN')",
            name="ck_users_role",
        ),
        Index("ix_users_role_active", "role", "is_active"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    phone: Mapped[str] = mapped_column(String(25), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="STUDENT")
    department: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    identifier_code: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    specialization: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    reset_token_hash: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    reset_token_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    complaints = relationship("Complaint", back_populates="student", foreign_keys="Complaint.student_id")
    reservations = relationship("Reservation", back_populates="student")
    notifications = relationship("Notification", back_populates="user", cascade="all, delete-orphan")


class Laboratory(TimestampMixin, Base):
    __tablename__ = "laboratories"
    __table_args__ = (
        CheckConstraint("capacity > 0", name="ck_laboratories_capacity_pos"),
        CheckConstraint(
            "status IN ('ACTIVE', 'MAINTENANCE', 'CLOSED', 'INACTIVE')",
            name="ck_laboratories_status",
        ),
        Index("ix_laboratories_building_floor", "building", "floor"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    lab_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    building: Mapped[str] = mapped_column(String(100), nullable=False)
    floor: Mapped[str] = mapped_column(String(30), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="ACTIVE")

    computers = relationship("Computer", back_populates="laboratory")


class Computer(TimestampMixin, Base):
    __tablename__ = "computers"
    __table_args__ = (
        CheckConstraint(
            "status IN ('AVAILABLE', 'OCCUPIED', 'FAULTY', 'UNDER_MAINTENANCE', 'OFFLINE')",
            name="ck_computers_status",
        ),
        Index("ix_computers_lab_status", "laboratory_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    computer_code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    laboratory_id: Mapped[int] = mapped_column(ForeignKey("laboratories.id", ondelete="RESTRICT"), nullable=False)
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    processor: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    ram: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    operating_system: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    installation_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(25), nullable=False, default="AVAILABLE")
    qr_token: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    # Explicitly distinguishes manual/user/admin status changes from automated machine telemetry
    last_status_source: Mapped[str] = mapped_column(String(40), nullable=False, default="ADMIN_INITIAL")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    laboratory = relationship("Laboratory", back_populates="computers")
    complaints = relationship("Complaint", back_populates="computer")
    maintenance_records = relationship("MaintenanceRecord", back_populates="computer")
    reservations = relationship("Reservation", back_populates="computer")


class Complaint(TimestampMixin, Base):
    __tablename__ = "complaints"
    __table_args__ = (
        CheckConstraint(
            "category IN ('KEYBOARD','MOUSE','MONITOR','CPU','NETWORK','SOFTWARE','OPERATING_SYSTEM','OTHER')",
            name="ck_complaints_category",
        ),
        CheckConstraint(
            "severity IN ('LOW','MEDIUM','HIGH','CRITICAL')",
            name="ck_complaints_severity",
        ),
        CheckConstraint(
            "status IN ('REPORTED','VERIFIED','ASSIGNED','IN_PROGRESS','WAITING_FOR_PARTS','RESOLVED','CLOSED','REOPENED','REJECTED')",
            name="ck_complaints_status",
        ),
        Index(
            "uq_active_complaint_computer_category",
            "computer_id",
            "category",
            unique=True,
            postgresql_where=text(
                "status IN ('REPORTED','VERIFIED','ASSIGNED','IN_PROGRESS','WAITING_FOR_PARTS','REOPENED')"
            ),
        ),
        Index("ix_complaints_status_severity", "status", "severity"),
        Index("ix_complaints_student_id", "student_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    reference_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    computer_id: Mapped[int] = mapped_column(ForeignKey("computers.id", ondelete="RESTRICT"), nullable=False)
    category: Mapped[str] = mapped_column(String(30), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False, default="MEDIUM")
    status: Mapped[str] = mapped_column(String(25), nullable=False, default="REPORTED")
    image_path: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    resolution_remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reopen_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reported_via_qr: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    is_escalated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    escalated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    escalation_level: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    escalation_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    verified_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    student = relationship("User", back_populates="complaints", foreign_keys=[student_id])
    verified_by = relationship("User", foreign_keys=[verified_by_id])
    computer = relationship("Computer", back_populates="complaints")
    history = relationship("ComplaintHistory", back_populates="complaint", cascade="all, delete-orphan", order_by="ComplaintHistory.created_at")
    assignments = relationship("TechnicianAssignment", back_populates="complaint", cascade="all, delete-orphan", order_by="TechnicianAssignment.assigned_at.desc()")
    maintenance_records = relationship("MaintenanceRecord", back_populates="complaint")
    feedback = relationship("Feedback", back_populates="complaint", uselist=False)


class ComplaintHistory(Base):
    __tablename__ = "complaint_history"
    __table_args__ = (Index("ix_complaint_history_complaint_id", "complaint_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    complaint_id: Mapped[int] = mapped_column(ForeignKey("complaints.id", ondelete="CASCADE"), nullable=False)
    previous_status: Mapped[Optional[str]] = mapped_column(String(25), nullable=True)
    new_status: Mapped[str] = mapped_column(String(25), nullable=False)
    updated_by_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_escalation: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    complaint = relationship("Complaint", back_populates="history")
    updated_by = relationship("User")


class TechnicianAssignment(TimestampMixin, Base):
    __tablename__ = "technician_assignments"
    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING','ACCEPTED','REJECTED','COMPLETED','REASSIGNED')",
            name="ck_tech_assignments_status",
        ),
        Index("ix_tech_assignments_technician_status", "technician_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    complaint_id: Mapped[int] = mapped_column(ForeignKey("complaints.id", ondelete="CASCADE"), nullable=False, index=True)
    technician_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    assigned_by_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING")
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    diagnosis_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    repair_image_path: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    responded_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    complaint = relationship("Complaint", back_populates="assignments")
    technician = relationship("User", foreign_keys=[technician_id])
    assigned_by = relationship("User", foreign_keys=[assigned_by_id])


class MaintenanceRecord(TimestampMixin, Base):
    __tablename__ = "maintenance_records"
    __table_args__ = (
        CheckConstraint("maintenance_type IN ('CORRECTIVE','PREVENTIVE')", name="ck_maint_type"),
        CheckConstraint("status IN ('SCHEDULED','IN_PROGRESS','COMPLETED','CANCELLED')", name="ck_maint_status"),
        CheckConstraint("repair_cost >= 0", name="ck_maint_cost_nonneg"),
        Index("ix_maint_computer_date", "computer_id", "repair_date"),
        Index("ix_maint_technician", "technician_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    computer_id: Mapped[int] = mapped_column(ForeignKey("computers.id", ondelete="RESTRICT"), nullable=False)
    complaint_id: Mapped[Optional[int]] = mapped_column(ForeignKey("complaints.id", ondelete="SET NULL"), nullable=True)
    technician_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    maintenance_type: Mapped[str] = mapped_column(String(20), nullable=False, default="CORRECTIVE")
    diagnosis: Mapped[str] = mapped_column(Text, nullable=False)
    repair_description: Mapped[str] = mapped_column(Text, nullable=False)
    replaced_components: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    repair_cost: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    repair_date: Mapped[date] = mapped_column(Date, nullable=False)
    next_scheduled_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="COMPLETED")
    resolution_remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    computer = relationship("Computer", back_populates="maintenance_records")
    complaint = relationship("Complaint", back_populates="maintenance_records")
    technician = relationship("User")


class SparePart(TimestampMixin, Base):
    __tablename__ = "spare_parts"
    __table_args__ = (
        CheckConstraint("quantity >= 0", name="ck_spare_parts_qty_nonneg"),
        CheckConstraint("min_threshold >= 0", name="ck_spare_parts_min_nonneg"),
        CheckConstraint("unit_cost >= 0", name="ck_spare_parts_cost_nonneg"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    part_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(60), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    min_threshold: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    supplier: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    last_restocked_at: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class Reservation(TimestampMixin, Base):
    """Seat reservation with PostgreSQL btree_gist EXCLUDE constraint (created in Alembic migration)."""
    __tablename__ = "reservations"
    __table_args__ = (
        CheckConstraint(
            "status IN ('CONFIRMED','ACTIVE','COMPLETED','CANCELLED','EXPIRED')",
            name="ck_reservations_status",
        ),
        CheckConstraint("end_at > start_at", name="ck_reservations_time_range"),
        Index("ix_reservations_computer_range", "computer_id", "start_at", "end_at"),
        Index("ix_reservations_student_status", "student_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    reservation_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    computer_id: Mapped[int] = mapped_column(ForeignKey("computers.id", ondelete="RESTRICT"), nullable=False)
    reservation_date: Mapped[date] = mapped_column(Date, nullable=False)
    start_time: Mapped[str] = mapped_column(String(8), nullable=False)  # HH:MM
    end_time: Mapped[str] = mapped_column(String(8), nullable=False)    # HH:MM
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    purpose: Mapped[Optional[str]] = mapped_column(String(240), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="CONFIRMED")
    cancellation_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    student = relationship("User", back_populates="reservations")
    computer = relationship("Computer", back_populates="reservations")


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_notifications_user_read", "user_id", "is_read", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    notification_type: Mapped[str] = mapped_column(String(30), nullable=False, default="SYSTEM")
    related_entity_type: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    related_entity_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    user = relationship("User", back_populates="notifications")


class Announcement(TimestampMixin, Base):
    __tablename__ = "announcements"
    __table_args__ = (
        CheckConstraint(
            "category IN ('GENERAL','MAINTENANCE','LAB_CLOSURE','URGENT')",
            name="ck_announcements_category",
        ),
        CheckConstraint(
            "status IN ('DRAFT','PUBLISHED','SCHEDULED','ARCHIVED')",
            name="ck_announcements_status",
        ),
        CheckConstraint(
            "target_role IN ('ALL','STUDENT','LAB_ASSISTANT','TECHNICIAN','ADMIN')",
            name="ck_announcements_target_role",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(25), nullable=False, default="GENERAL")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PUBLISHED")
    target_role: Mapped[str] = mapped_column(String(20), nullable=False, default="ALL")
    laboratory_id: Mapped[Optional[int]] = mapped_column(ForeignKey("laboratories.id", ondelete="SET NULL"), nullable=True)
    scheduled_for: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)

    created_by = relationship("User")
    laboratory = relationship("Laboratory")


class Feedback(Base):
    __tablename__ = "feedback"
    __table_args__ = (
        UniqueConstraint("complaint_id", name="uq_feedback_complaint_id"),
        CheckConstraint("rating >= 1 AND rating <= 5", name="ck_feedback_rating"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    complaint_id: Mapped[int] = mapped_column(ForeignKey("complaints.id", ondelete="CASCADE"), nullable=False)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    technician_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    comments: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    issue_resolved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    complaint = relationship("Complaint", back_populates="feedback")
    student = relationship("User", foreign_keys=[student_id])
    technician = relationship("User", foreign_keys=[technician_id])


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_created_at", "created_at"),
        Index("ix_audit_logs_entity", "entity_type", "entity_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False)
    entity_id: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    summary: Mapped[str] = mapped_column(String(280), nullable=False)
    details: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    user = relationship("User")
