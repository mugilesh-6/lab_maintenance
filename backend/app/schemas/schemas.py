from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.models.enums import (
    AnnouncementCategory,
    AnnouncementStatus,
    ComplaintSeverity,
    ComplaintStatus,
    ComputerStatus,
    FaultCategory,
    LabStatus,
    MaintenanceStatus,
    MaintenanceType,
    UserRole,
)
from app.utils.security import validate_password_strength, validate_phone_number


class ORMBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Auth & Users
# ---------------------------------------------------------------------------
class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    phone: str = Field(..., min_length=7, max_length=25)
    password: str = Field(..., min_length=8, max_length=128)
    confirm_password: str = Field(..., min_length=8, max_length=128)
    # Public registration strictly prohibits ADMIN self-assignment
    role: UserRole = UserRole.STUDENT
    department: Optional[str] = Field(default=None, max_length=120)
    identifier_code: Optional[str] = Field(default=None, max_length=50)

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        s = v.strip()
        if len(s) < 2:
            raise ValueError("Full name must be at least 2 characters long.")
        return s

    @field_validator("email")
    @classmethod
    def lowercase_email(cls, v: EmailStr) -> str:
        return str(v).strip().lower()

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        return validate_phone_number(v)

    @field_validator("password")
    @classmethod
    def check_password(cls, v: str) -> str:
        err = validate_password_strength(v)
        if err:
            raise ValueError(err)
        return v

    @model_validator(mode="after")
    def check_match_and_role(self):
        if self.password != self.confirm_password:
            raise ValueError("Password and confirm password do not match.")
        if self.role == UserRole.ADMIN:
            raise ValueError(
                "Public administrator registration is disabled. Contact the system administrator."
            )
        return self


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1)

    @field_validator("email")
    @classmethod
    def lower_email(cls, v: EmailStr) -> str:
        return str(v).strip().lower()


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=8, max_length=128)
    confirm_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def check_new_pw(cls, v: str) -> str:
        err = validate_password_strength(v)
        if err:
            raise ValueError(err)
        return v

    @model_validator(mode="after")
    def check_match(self):
        if self.new_password != self.confirm_password:
            raise ValueError("New password and confirm password do not match.")
        return self


class ForgotPasswordRequest(BaseModel):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def lower_email(cls, v: EmailStr) -> str:
        return str(v).strip().lower()


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=10)
    new_password: str = Field(..., min_length=8, max_length=128)
    confirm_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def check_pw(cls, v: str) -> str:
        err = validate_password_strength(v)
        if err:
            raise ValueError(err)
        return v

    @model_validator(mode="after")
    def check_match(self):
        if self.new_password != self.confirm_password:
            raise ValueError("New password and confirm password do not match.")
        return self


class UserOut(ORMBase):
    id: int
    full_name: str
    email: str
    phone: str
    role: str
    department: Optional[str] = None
    identifier_code: Optional[str] = None
    specialization: Optional[str] = None
    is_active: bool
    last_login_at: Optional[datetime] = None
    created_at: datetime


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    user: UserOut


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    phone: Optional[str] = Field(default=None, min_length=7, max_length=25)
    department: Optional[str] = Field(default=None, max_length=120)
    identifier_code: Optional[str] = Field(default=None, max_length=50)
    specialization: Optional[str] = Field(default=None, max_length=120)

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: Optional[str]) -> Optional[str]:
        return validate_phone_number(v) if v is not None else None


class AdminUserCreateRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    phone: str = Field(..., min_length=7, max_length=25)
    password: str = Field(..., min_length=8, max_length=128)
    role: UserRole
    department: Optional[str] = Field(default=None, max_length=120)
    identifier_code: Optional[str] = Field(default=None, max_length=50)
    specialization: Optional[str] = Field(default=None, max_length=120)

    @field_validator("email")
    @classmethod
    def lower_email(cls, v: EmailStr) -> str:
        return str(v).strip().lower()

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        return validate_phone_number(v)

    @field_validator("password")
    @classmethod
    def check_pw(cls, v: str) -> str:
        err = validate_password_strength(v)
        if err:
            raise ValueError(err)
        return v


class AdminUserUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    phone: Optional[str] = Field(default=None, min_length=7, max_length=25)
    role: Optional[UserRole] = None
    department: Optional[str] = Field(default=None, max_length=120)
    identifier_code: Optional[str] = Field(default=None, max_length=50)
    specialization: Optional[str] = Field(default=None, max_length=120)
    is_active: Optional[bool] = None

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: Optional[str]) -> Optional[str]:
        return validate_phone_number(v) if v is not None else None


# ---------------------------------------------------------------------------
# Laboratories & Computers
# ---------------------------------------------------------------------------
class LaboratoryCreate(BaseModel):
    lab_code: str = Field(..., min_length=2, max_length=40)
    name: str = Field(..., min_length=2, max_length=120)
    building: str = Field(..., min_length=1, max_length=100)
    floor: str = Field(..., min_length=1, max_length=30)
    description: Optional[str] = None
    capacity: int = Field(..., gt=0, le=500)
    status: LabStatus = LabStatus.ACTIVE

    @field_validator("lab_code")
    @classmethod
    def upper_code(cls, v: str) -> str:
        return v.strip().upper()


class LaboratoryUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    building: Optional[str] = Field(default=None, min_length=1, max_length=100)
    floor: Optional[str] = Field(default=None, min_length=1, max_length=30)
    description: Optional[str] = None
    capacity: Optional[int] = Field(default=None, gt=0, le=500)
    status: Optional[LabStatus] = None


class LaboratoryOut(ORMBase):
    id: int
    lab_code: str
    name: str
    building: str
    floor: str
    description: Optional[str] = None
    capacity: int
    status: str
    created_at: datetime
    updated_at: datetime
    total_computers: int = 0
    available_computers: int = 0
    occupied_computers: int = 0
    faulty_computers: int = 0
    maintenance_computers: int = 0
    offline_computers: int = 0
    health_score: float = 100.0
    health_category: str = "EXCELLENT"


class ComputerCreate(BaseModel):
    computer_code: str = Field(..., min_length=2, max_length=50)
    name: str = Field(..., min_length=2, max_length=120)
    laboratory_id: int
    ip_address: Optional[str] = Field(default=None, max_length=45)
    processor: Optional[str] = Field(default=None, max_length=120)
    ram: Optional[str] = Field(default=None, max_length=50)
    operating_system: Optional[str] = Field(default=None, max_length=100)
    installation_date: Optional[date] = None
    status: ComputerStatus = ComputerStatus.AVAILABLE
    notes: Optional[str] = None

    @field_validator("computer_code")
    @classmethod
    def upper_code(cls, v: str) -> str:
        return v.strip().upper()


class ComputerUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    laboratory_id: Optional[int] = None
    ip_address: Optional[str] = Field(default=None, max_length=45)
    processor: Optional[str] = Field(default=None, max_length=120)
    ram: Optional[str] = Field(default=None, max_length=50)
    operating_system: Optional[str] = Field(default=None, max_length=100)
    installation_date: Optional[date] = None
    status: Optional[ComputerStatus] = None
    is_active: Optional[bool] = None
    notes: Optional[str] = None


class ComputerStatusUpdate(BaseModel):
    status: ComputerStatus
    notes: Optional[str] = None


class ComputerOut(ORMBase):
    id: int
    computer_code: str
    name: str
    laboratory_id: int
    laboratory_name: Optional[str] = None
    laboratory_code: Optional[str] = None
    building: Optional[str] = None
    floor: Optional[str] = None
    ip_address: Optional[str] = None
    processor: Optional[str] = None
    ram: Optional[str] = None
    operating_system: Optional[str] = None
    installation_date: Optional[date] = None
    status: str
    qr_token: str
    last_status_source: str
    is_active: bool
    notes: Optional[str] = None
    active_complaints: int = 0
    total_complaints: int = 0
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Complaints & Assignments
# ---------------------------------------------------------------------------
class ComplaintHistoryOut(ORMBase):
    id: int
    previous_status: Optional[str] = None
    new_status: str
    updated_by_id: int
    updated_by_name: Optional[str] = None
    remarks: Optional[str] = None
    is_escalation: bool
    created_at: datetime


class AssignmentOut(ORMBase):
    id: int
    complaint_id: int
    technician_id: int
    technician_name: Optional[str] = None
    assigned_by_id: int
    assigned_by_name: Optional[str] = None
    status: str
    rejection_reason: Optional[str] = None
    diagnosis_notes: Optional[str] = None
    repair_image_path: Optional[str] = None
    assigned_at: datetime
    responded_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class FeedbackOut(ORMBase):
    id: int
    complaint_id: int
    student_id: int
    student_name: Optional[str] = None
    technician_id: Optional[int] = None
    technician_name: Optional[str] = None
    rating: int
    comments: Optional[str] = None
    issue_resolved: bool
    created_at: datetime


class ComplaintOut(ORMBase):
    id: int
    reference_code: str
    student_id: int
    student_name: Optional[str] = None
    computer_id: int
    computer_code: Optional[str] = None
    laboratory_id: Optional[int] = None
    laboratory_name: Optional[str] = None
    category: str
    title: str
    description: str
    severity: str
    status: str
    image_path: Optional[str] = None
    resolution_remarks: Optional[str] = None
    reopen_reason: Optional[str] = None
    reported_via_qr: bool
    due_at: datetime
    is_escalated: bool
    escalated_at: Optional[datetime] = None
    escalation_level: int
    escalation_note: Optional[str] = None
    verified_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    is_overdue: bool = False
    current_technician_id: Optional[int] = None
    current_technician_name: Optional[str] = None
    history: List[ComplaintHistoryOut] = []
    assignments: List[AssignmentOut] = []
    feedback: Optional[FeedbackOut] = None


class ComplaintStatusUpdateRequest(BaseModel):
    status: ComplaintStatus
    remarks: Optional[str] = Field(default=None, max_length=1000)


class ComplaintReopenRequest(BaseModel):
    reason: str = Field(..., min_length=5, max_length=1000)


class AssignTechnicianRequest(BaseModel):
    technician_id: int
    remarks: Optional[str] = Field(default=None, max_length=500)


class AssignmentRespondRequest(BaseModel):
    action: str = Field(..., pattern="^(ACCEPT|REJECT)$")
    rejection_reason: Optional[str] = Field(default=None, max_length=500)


# ---------------------------------------------------------------------------
# Maintenance & Spare Parts
# ---------------------------------------------------------------------------
class MaintenanceCreate(BaseModel):
    computer_id: int
    complaint_id: Optional[int] = None
    maintenance_type: MaintenanceType = MaintenanceType.PREVENTIVE
    diagnosis: str = Field(..., min_length=3, max_length=1500)
    repair_description: str = Field(..., min_length=3, max_length=2000)
    replaced_components: Optional[str] = Field(default=None, max_length=500)
    repair_cost: Decimal = Field(default=Decimal("0.00"), ge=0, le=999999)
    repair_date: date
    next_scheduled_date: Optional[date] = None
    status: MaintenanceStatus = MaintenanceStatus.COMPLETED
    resolution_remarks: Optional[str] = Field(default=None, max_length=1000)


class MaintenanceOut(ORMBase):
    id: int
    computer_id: int
    computer_code: Optional[str] = None
    laboratory_name: Optional[str] = None
    complaint_id: Optional[int] = None
    complaint_reference: Optional[str] = None
    technician_id: int
    technician_name: Optional[str] = None
    maintenance_type: str
    diagnosis: str
    repair_description: str
    replaced_components: Optional[str] = None
    repair_cost: float
    repair_date: date
    next_scheduled_date: Optional[date] = None
    status: str
    resolution_remarks: Optional[str] = None
    created_at: datetime


class SparePartCreate(BaseModel):
    part_code: str = Field(..., min_length=2, max_length=40)
    name: str = Field(..., min_length=2, max_length=120)
    category: str = Field(..., min_length=2, max_length=60)
    quantity: int = Field(..., ge=0)
    min_threshold: int = Field(default=3, ge=0)
    unit_cost: Decimal = Field(default=Decimal("0.00"), ge=0)
    supplier: Optional[str] = Field(default=None, max_length=120)
    last_restocked_at: Optional[date] = None
    notes: Optional[str] = None

    @field_validator("part_code")
    @classmethod
    def upper_code(cls, v: str) -> str:
        return v.strip().upper()


class SparePartUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    category: Optional[str] = Field(default=None, min_length=2, max_length=60)
    quantity: Optional[int] = Field(default=None, ge=0)
    min_threshold: Optional[int] = Field(default=None, ge=0)
    unit_cost: Optional[Decimal] = Field(default=None, ge=0)
    supplier: Optional[str] = Field(default=None, max_length=120)
    last_restocked_at: Optional[date] = None
    notes: Optional[str] = None


class SparePartOut(ORMBase):
    id: int
    part_code: str
    name: str
    category: str
    quantity: int
    min_threshold: int
    unit_cost: float
    supplier: Optional[str] = None
    last_restocked_at: Optional[date] = None
    notes: Optional[str] = None
    is_low_stock: bool = False
    updated_at: datetime


# ---------------------------------------------------------------------------
# Reservations
# ---------------------------------------------------------------------------
class ReservationCreate(BaseModel):
    computer_id: int
    reservation_date: date
    start_time: str = Field(..., pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    end_time: str = Field(..., pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    purpose: Optional[str] = Field(default=None, max_length=240)
    # Optional timezone offset minutes from client (defaults to UTC)
    tz_offset_minutes: int = Field(default=0, ge=-720, le=840)


class ReservationCancelRequest(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=500)


class ReservationOut(ORMBase):
    id: int
    reservation_code: str
    student_id: int
    student_name: Optional[str] = None
    computer_id: int
    computer_code: Optional[str] = None
    laboratory_id: Optional[int] = None
    laboratory_name: Optional[str] = None
    reservation_date: date
    start_time: str
    end_time: str
    start_at: datetime
    end_at: datetime
    purpose: Optional[str] = None
    status: str
    cancellation_reason: Optional[str] = None
    cancelled_at: Optional[datetime] = None
    created_at: datetime


# ---------------------------------------------------------------------------
# Notifications, Announcements, Feedback, Audit
# ---------------------------------------------------------------------------
class NotificationOut(ORMBase):
    id: int
    title: str
    message: str
    notification_type: str
    related_entity_type: Optional[str] = None
    related_entity_id: Optional[int] = None
    is_read: bool
    created_at: datetime


class AnnouncementCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=180)
    content: str = Field(..., min_length=5, max_length=4000)
    category: AnnouncementCategory = AnnouncementCategory.GENERAL
    status: AnnouncementStatus = AnnouncementStatus.PUBLISHED
    target_role: str = Field(default="ALL", pattern="^(ALL|STUDENT|LAB_ASSISTANT|TECHNICIAN|ADMIN)$")
    laboratory_id: Optional[int] = None
    scheduled_for: Optional[datetime] = None
    expires_at: Optional[datetime] = None


class AnnouncementUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=180)
    content: Optional[str] = Field(default=None, min_length=5, max_length=4000)
    category: Optional[AnnouncementCategory] = None
    status: Optional[AnnouncementStatus] = None
    target_role: Optional[str] = Field(default=None, pattern="^(ALL|STUDENT|LAB_ASSISTANT|TECHNICIAN|ADMIN)$")
    laboratory_id: Optional[int] = None
    scheduled_for: Optional[datetime] = None
    expires_at: Optional[datetime] = None


class AnnouncementOut(ORMBase):
    id: int
    title: str
    content: str
    category: str
    status: str
    target_role: str
    laboratory_id: Optional[int] = None
    laboratory_name: Optional[str] = None
    scheduled_for: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    created_by_id: int
    created_by_name: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class FeedbackCreate(BaseModel):
    complaint_id: int
    rating: int = Field(..., ge=1, le=5)
    comments: Optional[str] = Field(default=None, max_length=1000)
    issue_resolved: bool = True


class AuditLogOut(ORMBase):
    id: int
    user_id: Optional[int] = None
    user_name: Optional[str] = None
    action: str
    entity_type: str
    entity_id: Optional[str] = None
    summary: str
    details: Optional[dict] = None
    ip_address: Optional[str] = None
    created_at: datetime
