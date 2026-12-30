import React, { useCallback, useEffect, useState } from 'react';
import {
  CheckCircle2,
  Clock,
  RotateCcw,
  ShieldAlert,
  Star,
  UserPlus,
  Wrench,
} from 'lucide-react';
import {
  Button,
  Card,
  EmptyState,
  ErrorBanner,
  InputField,
  LoadingSkeleton,
  Modal,
  PageHeader,
  SelectField,
  StatusBadge,
  TextareaField,
} from '@/components/ui';
import { useAuth } from '@/hooks/useAuth';
import { useLiveUpdates } from '@/hooks/useLiveUpdates';
import { useToast } from '@/hooks/useToast';
import { api } from '@/services/api';
import type { Complaint, TechnicianRosterItem } from '@/types';
import { SEVERITIES, formatDateTime, humanizeEnum } from '@/utils/format';

const COMPLAINT_STATUSES = [
  'REPORTED',
  'VERIFIED',
  'ASSIGNED',
  'IN_PROGRESS',
  'WAITING_FOR_PARTS',
  'RESOLVED',
  'CLOSED',
  'REOPENED',
  'REJECTED',
];

export const ComplaintsPage: React.FC<{ title?: string }> = ({ title }) => {
  const { user } = useAuth();
  const toast = useToast();
  const isStaff = user?.role === 'ADMIN' || user?.role === 'LAB_ASSISTANT';
  const isTech = user?.role === 'TECHNICIAN';
  const isStudent = user?.role === 'STUDENT';

  const [complaints, setComplaints] = useState<Complaint[]>([]);
  const [technicians, setTechnicians] = useState<TechnicianRosterItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [statusFilter, setStatusFilter] = useState('');
  const [severityFilter, setSeverityFilter] = useState('');
  const [search, setSearch] = useState('');
  const [escalatedOnly, setEscalatedOnly] = useState(false);

  const [selected, setSelected] = useState<Complaint | null>(null);
  const [assignTechId, setAssignTechId] = useState('');
  const [assignRemarks, setAssignRemarks] = useState('');
  const [rejectReason, setRejectReason] = useState('');
  const [reopenReason, setReopenReason] = useState('');

  // Tech progress form
  const [progStatus, setProgStatus] = useState('IN_PROGRESS');
  const [progDiagnosis, setProgDiagnosis] = useState('');
  const [progDesc, setProgDesc] = useState('');
  const [progParts, setProgParts] = useState('');
  const [progCost, setProgCost] = useState('0');
  const [progRemarks, setProgRemarks] = useState('');
  const [progFile, setProgFile] = useState<File | null>(null);

  // Feedback form
  const [fbRating, setFbRating] = useState(5);
  const [fbComments, setFbComments] = useState('');
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      setError('');
      const list = await api.get<Complaint[]>('/complaints', {
        status: statusFilter,
        severity: severityFilter,
        search,
        escalated_only: escalatedOnly || undefined,
      });
      setComplaints(list);
      if (isStaff) {
        const techs = await api.get<TechnicianRosterItem[]>('/users/technicians', { active_only: true });
        setTechnicians(techs);
        if (!assignTechId && techs[0]) setAssignTechId(String(techs[0].id));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load complaints.');
    } finally {
      setLoading(false);
    }
  }, [statusFilter, severityFilter, search, escalatedOnly, isStaff, assignTechId]);

  useEffect(() => {
    void load();
  }, [load]);

  useLiveUpdates((evt) => {
    if (evt.event === 'complaint_updated' || evt.event === 'escalation_triggered') {
      void load();
    }
  });

  const openDetail = async (id: number) => {
    try {
      const full = await api.get<Complaint>(`/complaints/${id}`);
      setSelected(full);
      setProgStatus(full.status === 'ASSIGNED' ? 'IN_PROGRESS' : full.status === 'RESOLVED' ? 'RESOLVED' : 'IN_PROGRESS');
      setProgDiagnosis('');
      setProgDesc('');
      setProgParts('');
      setProgCost('0');
      setProgRemarks('');
      setProgFile(null);
      setRejectReason('');
      setReopenReason('');
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Could not fetch complaint details.');
    }
  };

  const refreshSelected = async () => {
    await load();
    if (selected) {
      const updated = await api.get<Complaint>(`/complaints/${selected.id}`);
      setSelected(updated);
    }
  };

  const handleStatusChange = async (newStatus: string, remarks?: string) => {
    if (!selected) return;
    setBusy(true);
    try {
      await api.patch(`/complaints/${selected.id}/status`, { status: newStatus, remarks });
      toast.success(`Status updated to ${humanizeEnum(newStatus)}.`);
      await refreshSelected();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Status update failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleAssign = async () => {
    if (!selected || !assignTechId) return;
    setBusy(true);
    try {
      await api.post(`/assignments/complaint/${selected.id}`, {
        technician_id: Number(assignTechId),
        remarks: assignRemarks || undefined,
      });
      toast.success('Technician assigned.');
      setAssignRemarks('');
      await refreshSelected();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Assignment failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleRespond = async (assignmentId: number, action: 'ACCEPT' | 'REJECT') => {
    setBusy(true);
    try {
      await api.post(`/assignments/${assignmentId}/respond`, {
        action,
        rejection_reason: action === 'REJECT' ? rejectReason : undefined,
      });
      toast.success(action === 'ACCEPT' ? 'Assignment accepted.' : 'Assignment rejected.');
      await refreshSelected();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Action failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleProgress = async (assignmentId: number, e: React.FormEvent) => {
    e.preventDefault();
    const fd = new FormData();
    fd.append('new_status', progStatus);
    fd.append('diagnosis_notes', progDiagnosis);
    fd.append('repair_description', progDesc);
    fd.append('replaced_components', progParts);
    fd.append('repair_cost', progCost);
    fd.append('resolution_remarks', progRemarks);
    if (progFile) fd.append('repair_image', progFile);

    setBusy(true);
    try {
      await api.postForm(`/assignments/${assignmentId}/progress`, fd);
      toast.success(`Repair updated to ${humanizeEnum(progStatus)}.`);
      await refreshSelected();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Failed to update repair progress.');
    } finally {
      setBusy(false);
    }
  };

  const handleVerifyRepair = async () => {
    if (!selected) return;
    setBusy(true);
    try {
      await api.post(`/complaints/${selected.id}/verify-repair`);
      toast.success('Repair verified and complaint closed.');
      await refreshSelected();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Failed to verify repair.');
    } finally {
      setBusy(false);
    }
  };

  const handleReopen = async () => {
    if (!selected) return;
    setBusy(true);
    try {
      await api.post(`/complaints/${selected.id}/reopen`, { reason: reopenReason });
      toast.info('Complaint reopened and escalated to staff.');
      setReopenReason('');
      await refreshSelected();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Could not reopen complaint.');
    } finally {
      setBusy(false);
    }
  };

  const handleFeedback = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected) return;
    setBusy(true);
    try {
      await api.post('/feedback', {
        complaint_id: selected.id,
        rating: fbRating,
        comments: fbComments,
        issue_resolved: true,
      });
      toast.success('Thank you for your feedback!');
      await refreshSelected();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Could not submit feedback.');
    } finally {
      setBusy(false);
    }
  };

  const myPendingAssignment = selected?.assignments.find(
    (a) => a.technician_id === user?.id && a.status === 'PENDING'
  );
  const myActiveAssignment = selected?.assignments.find(
    (a) => a.technician_id === user?.id && a.status === 'ACCEPTED'
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title={
          title ||
          (isStudent
            ? 'My Complaints & Tracking'
            : isTech
              ? 'Assigned Repair Queue'
              : 'Complaint Management & Escalations')
        }
        subtitle="Track complete status histories, SLA deadlines, technician assignments, and post-repair verification."
        actions={
          isStaff && (
            <label className="flex cursor-pointer items-center gap-2 rounded-lg border border-line bg-surface px-3 py-2 text-xs font-semibold dark:border-line-dark dark:bg-surface-elevated">
              <input
                type="checkbox"
                checked={escalatedOnly}
                onChange={(e) => setEscalatedOnly(e.target.checked)}
              />
              <ShieldAlert className="h-3.5 w-3.5 text-rose-600" />
              Escalated Only
            </label>
          )
        }
      />

      <Card className="p-4">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <InputField
            label="Search Tickets"
            placeholder="Reference ID, title, keyword..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <SelectField
            label="Status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
          >
            <option value="">All Statuses</option>
            {COMPLAINT_STATUSES.map((s) => (
              <option key={s} value={s}>
                {humanizeEnum(s)}
              </option>
            ))}
          </SelectField>
          <SelectField
            label="Severity"
            value={severityFilter}
            onChange={(e) => setSeverityFilter(e.target.value)}
          >
            <option value="">All Severities</option>
            {SEVERITIES.map((s) => (
              <option key={s} value={s}>
                {humanizeEnum(s)}
              </option>
            ))}
          </SelectField>
        </div>
      </Card>

      {error && <ErrorBanner message={error} onRetry={load} />}
      {loading ? (
        <LoadingSkeleton rows={6} />
      ) : complaints.length === 0 ? (
        <EmptyState
          title="No complaints found"
          description="There are no fault reports matching your selected filters."
        />
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-line bg-canvas/70 text-xs font-semibold uppercase tracking-wide text-ink-secondary dark:border-line-dark dark:bg-surface-elevated">
                <tr>
                  <th className="px-4 py-3">Ticket</th>
                  <th className="px-4 py-3">Computer</th>
                  <th className="px-4 py-3">Category</th>
                  <th className="px-4 py-3">Severity</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Technician</th>
                  <th className="px-4 py-3">SLA Due</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line dark:divide-line-dark">
                {complaints.map((c) => (
                  <tr key={c.id} className="hover:bg-canvas/40 dark:hover:bg-surface-elevated/40">
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-1.5">
                        <span className="font-mono text-xs font-bold text-emerald-primary dark:text-gold">
                          {c.reference_code}
                        </span>
                        {c.reported_via_qr && (
                          <span className="rounded bg-gold-soft px-1.5 py-0.5 text-[9px] font-bold text-gold-dark dark:bg-gold/15 dark:text-gold">
                            QR
                          </span>
                        )}
                      </div>
                      <div className="max-w-[230px] truncate text-xs text-ink-secondary">
                        {c.title}
                      </div>
                    </td>
                    <td className="px-4 py-3 font-mono text-xs font-semibold">
                      {c.computer_code}
                      <div className="font-sans text-[11px] font-normal text-ink-secondary">
                        {c.laboratory_name}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-xs">{humanizeEnum(c.category)}</td>
                    <td className="px-4 py-3">
                      <StatusBadge status={c.severity} />
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap gap-1">
                        <StatusBadge status={c.status} />
                        {c.is_escalated && <StatusBadge status="OVERDUE" />}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-xs text-ink-secondary">
                      {c.current_technician_name || 'Unassigned'}
                    </td>
                    <td className="px-4 py-3 text-xs">
                      <span className={c.is_overdue ? 'font-semibold text-rose-600' : 'text-ink-secondary'}>
                        {formatDateTime(c.due_at)}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <Button size="sm" variant="secondary" onClick={() => openDetail(c.id)}>
                        Manage
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {/* Detail & Workflow Modal */}
      <Modal
        open={Boolean(selected)}
        onClose={() => setSelected(null)}
        title={selected ? `${selected.reference_code} — ${selected.title}` : ''}
        subtitle={
          selected
            ? `${selected.computer_code} · ${selected.laboratory_name} · Reported by ${selected.student_name}`
            : ''
        }
        size="xl"
      >
        {selected && (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge status={selected.status} />
              <StatusBadge status={selected.severity} />
              <StatusBadge status={selected.category} />
              {selected.is_escalated && <StatusBadge status="OVERDUE" />}
              <span className="ml-auto inline-flex items-center gap-1 text-xs text-ink-secondary">
                <Clock className="h-3.5 w-3.5" />
                Due: {formatDateTime(selected.due_at)}
              </span>
            </div>

            <div className="rounded-xl border border-line bg-canvas/50 p-4 text-sm leading-relaxed dark:border-line-dark dark:bg-surface-elevated">
              {selected.description}
              {selected.image_path && (
                <div className="mt-3">
                  <img
                    src={selected.image_path}
                    alt="Fault attachment"
                    className="max-h-56 rounded-lg border border-line object-contain"
                  />
                </div>
              )}
              {selected.resolution_remarks && (
                <div className="mt-3 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-900 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-200">
                  <strong>Resolution Remarks:</strong> {selected.resolution_remarks}
                </div>
              )}
            </div>

            {/* Staff Actions: Verify / Assign / Close */}
            {isStaff && selected.status !== 'CLOSED' && (
              <div className="grid gap-4 md:grid-cols-2">
                <div className="rounded-xl border border-line p-4 dark:border-line-dark">
                  <div className="mb-2 flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-ink-secondary">
                    <UserPlus className="h-4 w-4 text-emerald-primary dark:text-gold" />
                    Assign Technician
                  </div>
                  <div className="space-y-3">
                    <SelectField
                      label="Active Technician"
                      value={assignTechId}
                      onChange={(e) => setAssignTechId(e.target.value)}
                    >
                      {technicians.map((t) => (
                        <option key={t.id} value={t.id}>
                          {t.full_name} ({t.active_assignments} active)
                        </option>
                      ))}
                    </SelectField>
                    <InputField
                      label="Assignment Notes"
                      placeholder="Optional instructions"
                      value={assignRemarks}
                      onChange={(e) => setAssignRemarks(e.target.value)}
                    />
                    <Button size="sm" onClick={handleAssign} loading={busy}>
                      Assign Technician
                    </Button>
                  </div>
                </div>

                <div className="flex flex-col justify-between rounded-xl border border-line p-4 dark:border-line-dark">
                  <div>
                    <div className="mb-2 text-xs font-bold uppercase tracking-wide text-ink-secondary">
                      Quick Verification Actions
                    </div>
                    <p className="text-xs text-ink-secondary">
                      Verify reported issues before dispatch, or reject invalid tickets.
                    </p>
                  </div>
                  <div className="mt-4 flex flex-wrap gap-2">
                    {selected.status === 'REPORTED' && (
                      <Button size="sm" onClick={() => handleStatusChange('VERIFIED', 'Fault verified by lab staff.')} loading={busy}>
                        Verify Fault
                      </Button>
                    )}
                    {selected.status === 'RESOLVED' && (
                      <Button size="sm" onClick={handleVerifyRepair} loading={busy}>
                        <CheckCircle2 className="h-4 w-4" />
                        Verify &amp; Close
                      </Button>
                    )}
                    {['REPORTED', 'VERIFIED'].includes(selected.status) && (
                      <Button
                        size="sm"
                        variant="danger"
                        onClick={() => handleStatusChange('REJECTED', 'Rejected after inspection.')}
                        loading={busy}
                      >
                        Reject
                      </Button>
                    )}
                  </div>
                </div>
              </div>
            )}

            {/* Technician Pending Accept/Reject */}
            {myPendingAssignment && (
              <div className="rounded-xl border border-gold/40 bg-gold-soft/40 p-4 dark:bg-gold/10">
                <h3 className="text-sm font-bold">Respond to Assignment</h3>
                <div className="mt-3 flex flex-col gap-3 sm:flex-row sm:items-end">
                  <div className="flex-1">
                    <InputField
                      label="Rejection Reason (Required if rejecting)"
                      placeholder="e.g., Currently handling higher priority lab outage"
                      value={rejectReason}
                      onChange={(e) => setRejectReason(e.target.value)}
                    />
                  </div>
                  <div className="flex gap-2">
                    <Button size="sm" onClick={() => handleRespond(myPendingAssignment.id, 'ACCEPT')} loading={busy}>
                      Accept Job
                    </Button>
                    <Button
                      size="sm"
                      variant="danger"
                      onClick={() => handleRespond(myPendingAssignment.id, 'REJECT')}
                      loading={busy}
                    >
                      Reject
                    </Button>
                  </div>
                </div>
              </div>
            )}

            {/* Technician Active Progress Form */}
            {(myActiveAssignment || (user?.role === 'ADMIN' && selected.assignments.some((a) => a.status === 'ACCEPTED'))) && (
              <form
                onSubmit={(e) => {
                  const target = myActiveAssignment || selected.assignments.find((a) => a.status === 'ACCEPTED')!;
                  void handleProgress(target.id, e);
                }}
                className="space-y-3 rounded-xl border border-emerald-200 bg-emerald-soft/25 p-4 dark:border-emerald-800 dark:bg-emerald-950/20"
              >
                <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-emerald-primary dark:text-gold">
                  <Wrench className="h-4 w-4" />
                  Update Repair Progress &amp; Maintenance Log
                </div>
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                  <SelectField
                    label="New Status"
                    value={progStatus}
                    onChange={(e) => setProgStatus(e.target.value)}
                  >
                    <option value="IN_PROGRESS">In Progress</option>
                    <option value="WAITING_FOR_PARTS">Waiting For Parts</option>
                    <option value="RESOLVED">Resolved (Log Repair)</option>
                  </SelectField>
                  <InputField
                    label="Replaced Components"
                    placeholder="e.g., HDMI Cable, PSU"
                    value={progParts}
                    onChange={(e) => setProgParts(e.target.value)}
                  />
                  <InputField
                    label="Repair Cost ($)"
                    type="number"
                    min="0"
                    step="0.01"
                    value={progCost}
                    onChange={(e) => setProgCost(e.target.value)}
                  />
                </div>
                <InputField
                  label="Diagnosis Notes"
                  placeholder="Root cause identified"
                  value={progDiagnosis}
                  onChange={(e) => setProgDiagnosis(e.target.value)}
                />
                <TextareaField
                  label="Repair Description / Resolution Remarks"
                  placeholder="Actions taken to restore workstation"
                  value={progDesc}
                  onChange={(e) => setProgDesc(e.target.value)}
                />
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <input
                    type="file"
                    accept=".jpg,.jpeg,.png,.webp"
                    className="text-xs"
                    onChange={(e) => setProgFile(e.target.files?.[0] || null)}
                  />
                  <Button type="submit" size="sm" loading={busy}>
                    Save Repair Update
                  </Button>
                </div>
              </form>
            )}

            {/* Student Verify / Reopen / Feedback */}
            {isStudent && selected.status === 'RESOLVED' && (
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-emerald-300 bg-emerald-50 p-4 dark:border-emerald-800 dark:bg-emerald-950/30">
                <div className="text-xs">
                  <strong>Repair marked resolved.</strong> Please verify the computer works properly.
                </div>
                <Button size="sm" onClick={handleVerifyRepair} loading={busy}>
                  <CheckCircle2 className="h-4 w-4" />
                  Confirm Fixed &amp; Close
                </Button>
              </div>
            )}

            {isStudent && ['RESOLVED', 'CLOSED'].includes(selected.status) && (
              <div className="grid gap-4 md:grid-cols-2">
                {!selected.feedback && (
                  <form onSubmit={handleFeedback} className="space-y-3 rounded-xl border border-line p-4 dark:border-line-dark">
                    <div className="flex items-center gap-2 text-xs font-bold uppercase text-ink-secondary">
                      <Star className="h-4 w-4 text-gold" />
                      Rate Repair Quality
                    </div>
                    <div className="flex gap-1.5">
                      {[1, 2, 3, 4, 5].map((star) => (
                        <button
                          key={star}
                          type="button"
                          onClick={() => setFbRating(star)}
                          className={`rounded-lg p-1.5 ${
                            star <= fbRating ? 'text-gold' : 'text-line dark:text-line-dark'
                          }`}
                        >
                          <Star className="h-5 w-5 fill-current" />
                        </button>
                      ))}
                    </div>
                    <TextareaField
                      label="Comments (Optional)"
                      value={fbComments}
                      onChange={(e) => setFbComments(e.target.value)}
                    />
                    <Button type="submit" size="sm" loading={busy}>
                      Submit Feedback
                    </Button>
                  </form>
                )}

                <div className="space-y-3 rounded-xl border border-line p-4 dark:border-line-dark">
                  <div className="flex items-center gap-2 text-xs font-bold uppercase text-rose-600">
                    <RotateCcw className="h-4 w-4" />
                    Issue Still Persisting?
                  </div>
                  <TextareaField
                    label="Reopen Reason"
                    placeholder="Explain why the issue was not resolved..."
                    value={reopenReason}
                    onChange={(e) => setReopenReason(e.target.value)}
                  />
                  <Button
                    size="sm"
                    variant="danger"
                    disabled={reopenReason.trim().length < 5}
                    onClick={handleReopen}
                    loading={busy}
                  >
                    Reopen Complaint
                  </Button>
                </div>
              </div>
            )}

            {/* Complete History Timeline */}
            <div>
              <h3 className="mb-3 text-sm font-bold">Audit &amp; Status History</h3>
              <div className="space-y-2.5 border-l-2 border-emerald-primary/25 pl-4">
                {selected.history.map((h) => (
                  <div key={h.id} className="relative text-xs">
                    <span
                      className={`absolute -left-[21px] top-1 h-2.5 w-2.5 rounded-full ${
                        h.is_escalation ? 'bg-rose-500' : 'bg-emerald-primary dark:bg-gold'
                      }`}
                    />
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-semibold">
                        {h.previous_status ? `${humanizeEnum(h.previous_status)} → ` : ''}
                        {humanizeEnum(h.new_status)}
                      </span>
                      {h.is_escalation && <StatusBadge status="OVERDUE" />}
                      <span className="text-ink-secondary">by {h.updated_by_name}</span>
                      <span className="text-ink-secondary/75">{formatDateTime(h.created_at)}</span>
                    </div>
                    {h.remarks && <p className="mt-0.5 text-ink-secondary">{h.remarks}</p>}
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
};
