export type UserRole = 'STUDENT' | 'LAB_ASSISTANT' | 'TECHNICIAN' | 'ADMIN';

export type LabStatus = 'ACTIVE' | 'MAINTENANCE' | 'CLOSED' | 'INACTIVE';

export type ComputerStatus =
  | 'AVAILABLE'
  | 'OCCUPIED'
  | 'FAULTY'
  | 'UNDER_MAINTENANCE'
  | 'OFFLINE';

export type FaultCategory =
  | 'KEYBOARD'
  | 'MOUSE'
  | 'MONITOR'
  | 'CPU'
  | 'NETWORK'
  | 'SOFTWARE'
  | 'OPERATING_SYSTEM'
  | 'OTHER';

export type ComplaintSeverity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

export type ComplaintStatus =
  | 'REPORTED'
  | 'VERIFIED'
  | 'ASSIGNED'
  | 'IN_PROGRESS'
  | 'WAITING_FOR_PARTS'
  | 'RESOLVED'
  | 'CLOSED'
  | 'REOPENED'
  | 'REJECTED';

export type ReservationStatus =
  | 'CONFIRMED'
  | 'ACTIVE'
  | 'COMPLETED'
  | 'CANCELLED'
  | 'EXPIRED';

export interface User {
  id: number;
  full_name: string;
  email: string;
  phone: string;
  role: UserRole;
  department?: string | null;
  identifier_code?: string | null;
  specialization?: string | null;
  is_active: boolean;
  last_login_at?: string | null;
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  expires_in_minutes: number;
  user: User;
}

export interface Laboratory {
  id: number;
  lab_code: string;
  name: string;
  building: string;
  floor: string;
  description?: string | null;
  capacity: number;
  status: LabStatus;
  created_at: string;
  updated_at: string;
  total_computers: number;
  available_computers: number;
  occupied_computers: number;
  faulty_computers: number;
  maintenance_computers: number;
  offline_computers: number;
  health_score: number;
  health_category: 'EXCELLENT' | 'GOOD' | 'NEEDS_ATTENTION' | 'CRITICAL';
}

export interface Computer {
  id: number;
  computer_code: string;
  name: string;
  laboratory_id: number;
  laboratory_name?: string | null;
  laboratory_code?: string | null;
  building?: string | null;
  floor?: string | null;
  ip_address?: string | null;
  processor?: string | null;
  ram?: string | null;
  operating_system?: string | null;
  installation_date?: string | null;
  status: ComputerStatus;
  qr_token: string;
  last_status_source: string;
  is_active: boolean;
  notes?: string | null;
  active_complaints: number;
  total_complaints: number;
  created_at: string;
  updated_at: string;
}

export interface ComplaintHistoryItem {
  id: number;
  previous_status?: string | null;
  new_status: string;
  updated_by_id: number;
  updated_by_name?: string | null;
  remarks?: string | null;
  is_escalation: boolean;
  created_at: string;
}

export interface TechnicianAssignment {
  id: number;
  complaint_id: number;
  technician_id: number;
  technician_name?: string | null;
  assigned_by_id: number;
  assigned_by_name?: string | null;
  status: 'PENDING' | 'ACCEPTED' | 'REJECTED' | 'COMPLETED' | 'REASSIGNED';
  rejection_reason?: string | null;
  diagnosis_notes?: string | null;
  repair_image_path?: string | null;
  assigned_at: string;
  responded_at?: string | null;
  completed_at?: string | null;
}

export interface FeedbackItem {
  id: number;
  complaint_id: number;
  student_id: number;
  student_name?: string | null;
  technician_id?: number | null;
  technician_name?: string | null;
  rating: number;
  comments?: string | null;
  issue_resolved: boolean;
  created_at: string;
}

export interface Complaint {
  id: number;
  reference_code: string;
  student_id: number;
  student_name?: string | null;
  computer_id: number;
  computer_code?: string | null;
  laboratory_id?: number | null;
  laboratory_name?: string | null;
  category: FaultCategory;
  title: string;
  description: string;
  severity: ComplaintSeverity;
  status: ComplaintStatus;
  image_path?: string | null;
  resolution_remarks?: string | null;
  reopen_reason?: string | null;
  reported_via_qr: boolean;
  due_at: string;
  is_escalated: boolean;
  escalated_at?: string | null;
  escalation_level: number;
  escalation_note?: string | null;
  verified_at?: string | null;
  resolved_at?: string | null;
  closed_at?: string | null;
  created_at: string;
  updated_at: string;
  is_overdue: boolean;
  current_technician_id?: number | null;
  current_technician_name?: string | null;
  history: ComplaintHistoryItem[];
  assignments: TechnicianAssignment[];
  feedback?: FeedbackItem | null;
}

export interface MaintenanceRecord {
  id: number;
  computer_id: number;
  computer_code?: string | null;
  laboratory_name?: string | null;
  complaint_id?: number | null;
  complaint_reference?: string | null;
  technician_id: number;
  technician_name?: string | null;
  maintenance_type: 'CORRECTIVE' | 'PREVENTIVE';
  diagnosis: string;
  repair_description: string;
  replaced_components?: string | null;
  repair_cost: number;
  repair_date: string;
  next_scheduled_date?: string | null;
  status: 'SCHEDULED' | 'IN_PROGRESS' | 'COMPLETED' | 'CANCELLED';
  resolution_remarks?: string | null;
  created_at: string;
}

export interface SparePart {
  id: number;
  part_code: string;
  name: string;
  category: string;
  quantity: number;
  min_threshold: number;
  unit_cost: number;
  supplier?: string | null;
  last_restocked_at?: string | null;
  notes?: string | null;
  is_low_stock: boolean;
  updated_at: string;
}

export interface Reservation {
  id: number;
  reservation_code: string;
  student_id: number;
  student_name?: string | null;
  computer_id: number;
  computer_code?: string | null;
  laboratory_id?: number | null;
  laboratory_name?: string | null;
  reservation_date: string;
  start_time: string;
  end_time: string;
  start_at: string;
  end_at: string;
  purpose?: string | null;
  status: ReservationStatus;
  cancellation_reason?: string | null;
  cancelled_at?: string | null;
  created_at: string;
}

export interface NotificationItem {
  id: number;
  title: string;
  message: string;
  notification_type: string;
  related_entity_type?: string | null;
  related_entity_id?: number | null;
  is_read: boolean;
  created_at: string;
}

export interface Announcement {
  id: number;
  title: string;
  content: string;
  category: 'GENERAL' | 'MAINTENANCE' | 'LAB_CLOSURE' | 'URGENT';
  status: 'DRAFT' | 'PUBLISHED' | 'SCHEDULED' | 'ARCHIVED';
  target_role: 'ALL' | UserRole;
  laboratory_id?: number | null;
  laboratory_name?: string | null;
  scheduled_for?: string | null;
  expires_at?: string | null;
  created_by_id: number;
  created_by_name?: string | null;
  created_at: string;
  updated_at: string;
}

export interface AuditLog {
  id: number;
  user_id?: number | null;
  user_name?: string | null;
  action: string;
  entity_type: string;
  entity_id?: string | null;
  summary: string;
  details?: Record<string, unknown> | null;
  ip_address?: string | null;
  created_at: string;
}

export interface TechnicianRosterItem {
  id: number;
  full_name: string;
  email: string;
  phone: string;
  department?: string | null;
  specialization?: string | null;
  is_active: boolean;
  active_assignments: number;
  completed_assignments: number;
}

export interface DashboardSummary {
  health: {
    score: number;
    category: 'EXCELLENT' | 'GOOD' | 'NEEDS_ATTENTION' | 'CRITICAL';
    total_computers: number;
    available: number;
    occupied: number;
    faulty: number;
    under_maintenance: number;
    offline: number;
    unresolved_complaints: number;
    formula: string;
  };
  status_source_notice: string;
  totals: {
    total_labs: number;
    total_computers: number;
    available_computers: number;
    occupied_computers: number;
    faulty_computers: number;
    under_maintenance: number;
    offline_computers: number;
    total_complaints: number;
    pending_complaints: number;
    resolved_complaints: number;
    escalated_complaints: number;
    active_reservations: number;
    pending_assignments: number;
    my_complaints: number;
    my_reservations: number;
    avg_feedback_rating: number;
  };
  trends: Array<{ date: string; reported: number; resolved: number }>;
  categories: Array<{ category: string; count: number }>;
  recent_complaints: Complaint[];
  recent_maintenance: MaintenanceRecord[];
}
