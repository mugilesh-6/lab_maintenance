from enum import Enum


class UserRole(str, Enum):
    STUDENT = "STUDENT"
    LAB_ASSISTANT = "LAB_ASSISTANT"
    TECHNICIAN = "TECHNICIAN"
    ADMIN = "ADMIN"


class LabStatus(str, Enum):
    ACTIVE = "ACTIVE"
    MAINTENANCE = "MAINTENANCE"
    CLOSED = "CLOSED"
    INACTIVE = "INACTIVE"


class ComputerStatus(str, Enum):
    AVAILABLE = "AVAILABLE"
    OCCUPIED = "OCCUPIED"
    FAULTY = "FAULTY"
    UNDER_MAINTENANCE = "UNDER_MAINTENANCE"
    OFFLINE = "OFFLINE"


class FaultCategory(str, Enum):
    KEYBOARD = "KEYBOARD"
    MOUSE = "MOUSE"
    MONITOR = "MONITOR"
    CPU = "CPU"
    NETWORK = "NETWORK"
    SOFTWARE = "SOFTWARE"
    OPERATING_SYSTEM = "OPERATING_SYSTEM"
    OTHER = "OTHER"


class ComplaintSeverity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class ComplaintStatus(str, Enum):
    REPORTED = "REPORTED"
    VERIFIED = "VERIFIED"
    ASSIGNED = "ASSIGNED"
    IN_PROGRESS = "IN_PROGRESS"
    WAITING_FOR_PARTS = "WAITING_FOR_PARTS"
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"
    REOPENED = "REOPENED"
    REJECTED = "REJECTED"


ACTIVE_COMPLAINT_STATUSES = (
    ComplaintStatus.REPORTED.value,
    ComplaintStatus.VERIFIED.value,
    ComplaintStatus.ASSIGNED.value,
    ComplaintStatus.IN_PROGRESS.value,
    ComplaintStatus.WAITING_FOR_PARTS.value,
    ComplaintStatus.REOPENED.value,
)


class AssignmentStatus(str, Enum):
    PENDING = "PENDING"
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    COMPLETED = "COMPLETED"
    REASSIGNED = "REASSIGNED"


class MaintenanceType(str, Enum):
    CORRECTIVE = "CORRECTIVE"
    PREVENTIVE = "PREVENTIVE"


class MaintenanceStatus(str, Enum):
    SCHEDULED = "SCHEDULED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class ReservationStatus(str, Enum):
    CONFIRMED = "CONFIRMED"
    ACTIVE = "ACTIVE"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"


class NotificationType(str, Enum):
    COMPLAINT = "COMPLAINT"
    ASSIGNMENT = "ASSIGNMENT"
    ESCALATION = "ESCALATION"
    RESERVATION = "RESERVATION"
    MAINTENANCE = "MAINTENANCE"
    ANNOUNCEMENT = "ANNOUNCEMENT"
    SYSTEM = "SYSTEM"


class AnnouncementCategory(str, Enum):
    GENERAL = "GENERAL"
    MAINTENANCE = "MAINTENANCE"
    LAB_CLOSURE = "LAB_CLOSURE"
    URGENT = "URGENT"


class AnnouncementStatus(str, Enum):
    DRAFT = "DRAFT"
    PUBLISHED = "PUBLISHED"
    SCHEDULED = "SCHEDULED"
    ARCHIVED = "ARCHIVED"
