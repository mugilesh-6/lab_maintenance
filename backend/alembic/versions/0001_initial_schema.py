"""Initial LabPulse PostgreSQL 16 schema with btree_gist reservation exclusion constraint.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-30
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Enable btree_gist for concurrency-safe EXCLUDE constraint on reservations
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist;")

    # 1. users
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("full_name", sa.String(120), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("phone", sa.String(25), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(20), nullable=False, server_default="STUDENT"),
        sa.Column("department", sa.String(120), nullable=True),
        sa.Column("identifier_code", sa.String(50), nullable=True),
        sa.Column("specialization", sa.String(120), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reset_token_hash", sa.String(255), nullable=True),
        sa.Column("reset_token_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("role IN ('STUDENT', 'LAB_ASSISTANT', 'TECHNICIAN', 'ADMIN')", name="ck_users_role"),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )
    op.create_index("ix_users_id", "users", ["id"])
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_index("ix_users_role_active", "users", ["role", "is_active"])

    # 2. laboratories
    op.create_table(
        "laboratories",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("lab_code", sa.String(40), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("building", sa.String(100), nullable=False),
        sa.Column("floor", sa.String(30), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("capacity", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="ACTIVE"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("capacity > 0", name="ck_laboratories_capacity_pos"),
        sa.CheckConstraint("status IN ('ACTIVE', 'MAINTENANCE', 'CLOSED', 'INACTIVE')", name="ck_laboratories_status"),
        sa.UniqueConstraint("lab_code", name="uq_laboratories_lab_code"),
    )
    op.create_index("ix_laboratories_id", "laboratories", ["id"])
    op.create_index("ix_laboratories_lab_code", "laboratories", ["lab_code"], unique=True)
    op.create_index("ix_laboratories_building_floor", "laboratories", ["building", "floor"])

    # 3. computers
    op.create_table(
        "computers",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("computer_code", sa.String(50), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("laboratory_id", sa.Integer(), sa.ForeignKey("laboratories.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("ip_address", sa.String(45), nullable=True),
        sa.Column("processor", sa.String(120), nullable=True),
        sa.Column("ram", sa.String(50), nullable=True),
        sa.Column("operating_system", sa.String(100), nullable=True),
        sa.Column("installation_date", sa.Date(), nullable=True),
        sa.Column("status", sa.String(25), nullable=False, server_default="AVAILABLE"),
        sa.Column("qr_token", sa.String(64), nullable=False),
        sa.Column("last_status_source", sa.String(40), nullable=False, server_default="ADMIN_INITIAL"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint(
            "status IN ('AVAILABLE', 'OCCUPIED', 'FAULTY', 'UNDER_MAINTENANCE', 'OFFLINE')",
            name="ck_computers_status",
        ),
        sa.UniqueConstraint("computer_code", name="uq_computers_computer_code"),
        sa.UniqueConstraint("qr_token", name="uq_computers_qr_token"),
    )
    op.create_index("ix_computers_id", "computers", ["id"])
    op.create_index("ix_computers_computer_code", "computers", ["computer_code"], unique=True)
    op.create_index("ix_computers_qr_token", "computers", ["qr_token"], unique=True)
    op.create_index("ix_computers_lab_status", "computers", ["laboratory_id", "status"])

    # 4. complaints
    op.create_table(
        "complaints",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("reference_code", sa.String(40), nullable=False),
        sa.Column("student_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("computer_id", sa.Integer(), sa.ForeignKey("computers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("category", sa.String(30), nullable=False),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("severity", sa.String(20), nullable=False, server_default="MEDIUM"),
        sa.Column("status", sa.String(25), nullable=False, server_default="REPORTED"),
        sa.Column("image_path", sa.String(255), nullable=True),
        sa.Column("resolution_remarks", sa.Text(), nullable=True),
        sa.Column("reopen_reason", sa.Text(), nullable=True),
        sa.Column("reported_via_qr", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_escalated", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("escalated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("escalation_level", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("escalation_note", sa.Text(), nullable=True),
        sa.Column("verified_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint(
            "category IN ('KEYBOARD','MOUSE','MONITOR','CPU','NETWORK','SOFTWARE','OPERATING_SYSTEM','OTHER')",
            name="ck_complaints_category",
        ),
        sa.CheckConstraint("severity IN ('LOW','MEDIUM','HIGH','CRITICAL')", name="ck_complaints_severity"),
        sa.CheckConstraint(
            "status IN ('REPORTED','VERIFIED','ASSIGNED','IN_PROGRESS','WAITING_FOR_PARTS','RESOLVED','CLOSED','REOPENED','REJECTED')",
            name="ck_complaints_status",
        ),
        sa.UniqueConstraint("reference_code", name="uq_complaints_reference_code"),
    )
    op.create_index("ix_complaints_id", "complaints", ["id"])
    op.create_index("ix_complaints_reference_code", "complaints", ["reference_code"], unique=True)
    op.create_index("ix_complaints_status_severity", "complaints", ["status", "severity"])
    op.create_index("ix_complaints_student_id", "complaints", ["student_id"])
    op.execute(
        """
        CREATE UNIQUE INDEX uq_active_complaint_computer_category
        ON complaints (computer_id, category)
        WHERE status IN ('REPORTED','VERIFIED','ASSIGNED','IN_PROGRESS','WAITING_FOR_PARTS','REOPENED');
        """
    )

    # 5. complaint_history
    op.create_table(
        "complaint_history",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("complaint_id", sa.Integer(), sa.ForeignKey("complaints.id", ondelete="CASCADE"), nullable=False),
        sa.Column("previous_status", sa.String(25), nullable=True),
        sa.Column("new_status", sa.String(25), nullable=False),
        sa.Column("updated_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("remarks", sa.Text(), nullable=True),
        sa.Column("is_escalation", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_complaint_history_complaint_id", "complaint_history", ["complaint_id"])

    # 6. technician_assignments
    op.create_table(
        "technician_assignments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("complaint_id", sa.Integer(), sa.ForeignKey("complaints.id", ondelete="CASCADE"), nullable=False),
        sa.Column("technician_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("assigned_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="PENDING"),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("diagnosis_notes", sa.Text(), nullable=True),
        sa.Column("repair_image_path", sa.String(255), nullable=True),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint(
            "status IN ('PENDING','ACCEPTED','REJECTED','COMPLETED','REASSIGNED')",
            name="ck_tech_assignments_status",
        ),
    )
    op.create_index("ix_tech_assignments_complaint_id", "technician_assignments", ["complaint_id"])
    op.create_index("ix_tech_assignments_technician_status", "technician_assignments", ["technician_id", "status"])

    # 7. maintenance_records
    op.create_table(
        "maintenance_records",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("computer_id", sa.Integer(), sa.ForeignKey("computers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("complaint_id", sa.Integer(), sa.ForeignKey("complaints.id", ondelete="SET NULL"), nullable=True),
        sa.Column("technician_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("maintenance_type", sa.String(20), nullable=False, server_default="CORRECTIVE"),
        sa.Column("diagnosis", sa.Text(), nullable=False),
        sa.Column("repair_description", sa.Text(), nullable=False),
        sa.Column("replaced_components", sa.Text(), nullable=True),
        sa.Column("repair_cost", sa.Numeric(10, 2), nullable=False, server_default="0.00"),
        sa.Column("repair_date", sa.Date(), nullable=False),
        sa.Column("next_scheduled_date", sa.Date(), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="COMPLETED"),
        sa.Column("resolution_remarks", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("maintenance_type IN ('CORRECTIVE','PREVENTIVE')", name="ck_maint_type"),
        sa.CheckConstraint("status IN ('SCHEDULED','IN_PROGRESS','COMPLETED','CANCELLED')", name="ck_maint_status"),
        sa.CheckConstraint("repair_cost >= 0", name="ck_maint_cost_nonneg"),
    )
    op.create_index("ix_maint_computer_date", "maintenance_records", ["computer_id", "repair_date"])
    op.create_index("ix_maint_technician", "maintenance_records", ["technician_id"])

    # 8. spare_parts
    op.create_table(
        "spare_parts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("part_code", sa.String(40), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("category", sa.String(60), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("min_threshold", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("unit_cost", sa.Numeric(10, 2), nullable=False, server_default="0.00"),
        sa.Column("supplier", sa.String(120), nullable=True),
        sa.Column("last_restocked_at", sa.Date(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("quantity >= 0", name="ck_spare_parts_qty_nonneg"),
        sa.CheckConstraint("min_threshold >= 0", name="ck_spare_parts_min_nonneg"),
        sa.CheckConstraint("unit_cost >= 0", name="ck_spare_parts_cost_nonneg"),
        sa.UniqueConstraint("part_code", name="uq_spare_parts_part_code"),
    )
    op.create_index("ix_spare_parts_part_code", "spare_parts", ["part_code"], unique=True)

    # 9. reservations + PostgreSQL EXCLUDE constraint
    op.create_table(
        "reservations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("reservation_code", sa.String(40), nullable=False),
        sa.Column("student_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("computer_id", sa.Integer(), sa.ForeignKey("computers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("reservation_date", sa.Date(), nullable=False),
        sa.Column("start_time", sa.String(8), nullable=False),
        sa.Column("end_time", sa.String(8), nullable=False),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("purpose", sa.String(240), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="CONFIRMED"),
        sa.Column("cancellation_reason", sa.Text(), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint(
            "status IN ('CONFIRMED','ACTIVE','COMPLETED','CANCELLED','EXPIRED')",
            name="ck_reservations_status",
        ),
        sa.CheckConstraint("end_at > start_at", name="ck_reservations_time_range"),
        sa.UniqueConstraint("reservation_code", name="uq_reservations_code"),
    )
    op.create_index("ix_reservations_reservation_code", "reservations", ["reservation_code"], unique=True)
    op.create_index("ix_reservations_computer_range", "reservations", ["computer_id", "start_at", "end_at"])
    op.create_index("ix_reservations_student_status", "reservations", ["student_id", "status"])
    op.execute(
        """
        ALTER TABLE reservations
        ADD CONSTRAINT ex_reservations_no_overlap
        EXCLUDE USING gist (
            computer_id WITH =,
            tstzrange(start_at, end_at, '[)') WITH &&
        )
        WHERE (status IN ('CONFIRMED', 'ACTIVE'));
        """
    )

    # 10. notifications
    op.create_table(
        "notifications",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("notification_type", sa.String(30), nullable=False, server_default="SYSTEM"),
        sa.Column("related_entity_type", sa.String(40), nullable=True),
        sa.Column("related_entity_id", sa.Integer(), nullable=True),
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_notifications_user_read", "notifications", ["user_id", "is_read", "created_at"])

    # 11. announcements
    op.create_table(
        "announcements",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(180), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("category", sa.String(25), nullable=False, server_default="GENERAL"),
        sa.Column("status", sa.String(20), nullable=False, server_default="PUBLISHED"),
        sa.Column("target_role", sa.String(20), nullable=False, server_default="ALL"),
        sa.Column("laboratory_id", sa.Integer(), sa.ForeignKey("laboratories.id", ondelete="SET NULL"), nullable=True),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint(
            "category IN ('GENERAL','MAINTENANCE','LAB_CLOSURE','URGENT')",
            name="ck_announcements_category",
        ),
        sa.CheckConstraint(
            "status IN ('DRAFT','PUBLISHED','SCHEDULED','ARCHIVED')",
            name="ck_announcements_status",
        ),
        sa.CheckConstraint(
            "target_role IN ('ALL','STUDENT','LAB_ASSISTANT','TECHNICIAN','ADMIN')",
            name="ck_announcements_target_role",
        ),
    )

    # 12. feedback
    op.create_table(
        "feedback",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("complaint_id", sa.Integer(), sa.ForeignKey("complaints.id", ondelete="CASCADE"), nullable=False),
        sa.Column("student_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("technician_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("comments", sa.Text(), nullable=True),
        sa.Column("issue_resolved", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("complaint_id", name="uq_feedback_complaint_id"),
        sa.CheckConstraint("rating >= 1 AND rating <= 5", name="ck_feedback_rating"),
    )

    # 13. audit_logs
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("action", sa.String(80), nullable=False),
        sa.Column("entity_type", sa.String(50), nullable=False),
        sa.Column("entity_id", sa.String(60), nullable=True),
        sa.Column("summary", sa.String(280), nullable=False),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("ip_address", sa.String(45), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"])
    op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"])
    op.create_index("ix_audit_logs_entity", "audit_logs", ["entity_type", "entity_id"])


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.drop_table("feedback")
    op.drop_table("announcements")
    op.drop_table("notifications")
    op.execute("ALTER TABLE reservations DROP CONSTRAINT IF EXISTS ex_reservations_no_overlap;")
    op.drop_table("reservations")
    op.drop_table("spare_parts")
    op.drop_table("maintenance_records")
    op.drop_table("technician_assignments")
    op.drop_table("complaint_history")
    op.execute("DROP INDEX IF EXISTS uq_active_complaint_computer_category;")
    op.drop_table("complaints")
    op.drop_table("computers")
    op.drop_table("laboratories")
    op.drop_table("users")
