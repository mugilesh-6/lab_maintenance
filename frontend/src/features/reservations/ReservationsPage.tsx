import React, { useCallback, useEffect, useState } from 'react';
import { CalendarClock, Plus, XCircle } from 'lucide-react';
import {
  Button,
  Card,
  ConfirmDialog,
  EmptyState,
  ErrorBanner,
  InputField,
  LoadingSkeleton,
  Modal,
  PageHeader,
  SelectField,
  StatusBadge,
} from '@/components/ui';
import { useAuth } from '@/hooks/useAuth';
import { useLiveUpdates } from '@/hooks/useLiveUpdates';
import { useToast } from '@/hooks/useToast';
import { api } from '@/services/api';
import type { Computer, Laboratory, Reservation } from '@/types';
import { humanizeEnum } from '@/utils/format';

export const ReservationsPage: React.FC = () => {
  const { user } = useAuth();
  const toast = useToast();
  const isStudent = user?.role === 'STUDENT';

  const [reservations, setReservations] = useState<Reservation[]>([]);
  const [labs, setLabs] = useState<Laboratory[]>([]);
  const [computers, setComputers] = useState<Computer[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [statusFilter, setStatusFilter] = useState('');

  const [bookOpen, setBookOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [cancelTarget, setCancelTarget] = useState<Reservation | null>(null);

  const tomorrow = new Date(Date.now() + 86400000).toISOString().slice(0, 10);
  const [labId, setLabId] = useState('');
  const [form, setForm] = useState({
    computer_id: '',
    reservation_date: tomorrow,
    start_time: '10:00',
    end_time: '12:00',
    purpose: '',
  });

  const load = useCallback(async () => {
    try {
      setError('');
      const [resList, labList] = await Promise.all([
        api.get<Reservation[]>('/reservations', { status: statusFilter }),
        api.get<Laboratory[]>('/laboratories', { status: 'ACTIVE' }),
      ]);
      setReservations(resList);
      setLabs(labList);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load reservations.');
    } finally {
      setLoading(false);
    }
  }, [statusFilter]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    void api
      .get<Computer[]>('/computers', { laboratory_id: labId || undefined })
      .then((list) => {
        setComputers(list);
        const firstAvailable = list.find((c) => c.status === 'AVAILABLE') || list[0];
        if (firstAvailable) {
          setForm((f) => ({ ...f, computer_id: String(firstAvailable.id) }));
        }
      });
  }, [labId]);

  useLiveUpdates((evt) => {
    if (evt.event === 'reservation_updated' || evt.event === 'computer_updated') {
      void load();
    }
  });

  const handleBook = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.post('/reservations', {
        ...form,
        computer_id: Number(form.computer_id),
        tz_offset_minutes: new Date().getTimezoneOffset(),
      });
      toast.success('Workstation reserved successfully!');
      setBookOpen(false);
      setForm({ ...form, purpose: '' });
      await load();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Could not complete reservation.');
    } finally {
      setSaving(false);
    }
  };

  const handleCancel = async () => {
    if (!cancelTarget) return;
    try {
      await api.post(`/reservations/${cancelTarget.id}/cancel`, {
        reason: 'Cancelled from LabPulse portal.',
      });
      toast.info(`Reservation ${cancelTarget.reservation_code} cancelled.`);
      setCancelTarget(null);
      await load();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Failed to cancel reservation.');
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title={isStudent ? 'Smart Seat Reservations' : 'Reservation Management'}
        subtitle="Concurrency-safe workstation booking backed by PostgreSQL transactions and btree_gist overlap exclusion."
        actions={
          <Button onClick={() => setBookOpen(true)}>
            <Plus className="h-4 w-4" />
            Reserve Computer
          </Button>
        }
      />

      <Card className="p-4">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div className="w-60">
            <SelectField
              label="Filter by Status"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
            >
              <option value="">All Bookings</option>
              <option value="CONFIRMED">Confirmed</option>
              <option value="ACTIVE">Active</option>
              <option value="COMPLETED">Completed</option>
              <option value="CANCELLED">Cancelled</option>
              <option value="EXPIRED">Expired</option>
            </SelectField>
          </div>
          <div className="flex items-center gap-2 text-xs text-ink-secondary">
            <CalendarClock className="h-4 w-4 text-emerald-primary dark:text-gold" />
            Faulty, maintenance, and offline systems are blocked automatically.
          </div>
        </div>
      </Card>

      {error && <ErrorBanner message={error} onRetry={load} />}
      {loading ? (
        <LoadingSkeleton rows={5} />
      ) : reservations.length === 0 ? (
        <EmptyState
          title="No reservations found"
          description="Book an available computer slot to get started."
          action={<Button onClick={() => setBookOpen(true)}>Reserve Now</Button>}
        />
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-line bg-canvas/70 text-xs font-semibold uppercase text-ink-secondary dark:border-line-dark dark:bg-surface-elevated">
                <tr>
                  <th className="px-4 py-3">Booking Code</th>
                  <th className="px-4 py-3">Computer</th>
                  {!isStudent && <th className="px-4 py-3">Student</th>}
                  <th className="px-4 py-3">Date &amp; Time</th>
                  <th className="px-4 py-3">Purpose</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line dark:divide-line-dark">
                {reservations.map((r) => (
                  <tr key={r.id} className="hover:bg-canvas/40 dark:hover:bg-surface-elevated/40">
                    <td className="px-4 py-3 font-mono text-xs font-bold text-emerald-primary dark:text-gold">
                      {r.reservation_code}
                    </td>
                    <td className="px-4 py-3">
                      <div className="font-mono text-xs font-semibold">{r.computer_code}</div>
                      <div className="text-[11px] text-ink-secondary">{r.laboratory_name}</div>
                    </td>
                    {!isStudent && <td className="px-4 py-3 text-xs">{r.student_name}</td>}
                    <td className="px-4 py-3 text-xs">
                      <div className="font-semibold">{r.reservation_date}</div>
                      <div className="text-ink-secondary">
                        {r.start_time} – {r.end_time}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-xs text-ink-secondary">{r.purpose || '—'}</td>
                    <td className="px-4 py-3">
                      <StatusBadge status={r.status} />
                    </td>
                    <td className="px-4 py-3 text-right">
                      {['CONFIRMED', 'ACTIVE'].includes(r.status) && (
                        <Button size="sm" variant="ghost" onClick={() => setCancelTarget(r)}>
                          <XCircle className="h-4 w-4 text-rose-600" />
                          Cancel
                        </Button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      <Modal
        open={bookOpen}
        onClose={() => setBookOpen(false)}
        title="Reserve a Computer Workstation"
        subtitle="Overlapping slots are prevented atomically at the PostgreSQL database layer."
      >
        <form onSubmit={handleBook} className="space-y-4">
          <SelectField label="Laboratory" value={labId} onChange={(e) => setLabId(e.target.value)}>
            <option value="">All Active Laboratories</option>
            {labs.map((l) => (
              <option key={l.id} value={l.id}>
                {l.lab_code} — {l.name}
              </option>
            ))}
          </SelectField>

          <SelectField
            label="Workstation"
            required
            value={form.computer_id}
            onChange={(e) => setForm({ ...form, computer_id: e.target.value })}
          >
            {computers.map((pc) => (
              <option key={pc.id} value={pc.id}>
                {pc.computer_code} ({humanizeEnum(pc.status)}) — {pc.laboratory_name}
              </option>
            ))}
          </SelectField>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <InputField
              label="Date"
              type="date"
              required
              min={new Date().toISOString().slice(0, 10)}
              value={form.reservation_date}
              onChange={(e) => setForm({ ...form, reservation_date: e.target.value })}
            />
            <InputField
              label="Start Time"
              type="time"
              required
              value={form.start_time}
              onChange={(e) => setForm({ ...form, start_time: e.target.value })}
            />
            <InputField
              label="End Time"
              type="time"
              required
              value={form.end_time}
              onChange={(e) => setForm({ ...form, end_time: e.target.value })}
            />
          </div>

          <InputField
            label="Purpose (Optional)"
            placeholder="e.g., Operating Systems lab project"
            value={form.purpose}
            onChange={(e) => setForm({ ...form, purpose: e.target.value })}
          />

          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setBookOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={saving}>
              Confirm Reservation
            </Button>
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        open={Boolean(cancelTarget)}
        danger
        title="Cancel Reservation"
        message={`Cancel booking ${cancelTarget?.reservation_code} for ${cancelTarget?.computer_code} (${cancelTarget?.reservation_date} ${cancelTarget?.start_time}–${cancelTarget?.end_time})?`}
        confirmLabel="Cancel Booking"
        onCancel={() => setCancelTarget(null)}
        onConfirm={handleCancel}
      />
    </div>
  );
};
