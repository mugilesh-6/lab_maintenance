import React, { useCallback, useEffect, useState } from 'react';
import { AlertTriangle, Lightbulb, Plus, Wrench } from 'lucide-react';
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
import { useToast } from '@/hooks/useToast';
import { api } from '@/services/api';
import type { Computer, MaintenanceRecord } from '@/types';

interface RecurringItem {
  computer_id: number;
  computer_code: string;
  computer_name: string;
  lab_name: string;
  complaint_count: number;
  top_category: string;
  needs_inspection: boolean;
}

interface Recommendation {
  rule: string;
  priority: string;
  computer_code: string;
  lab_name: string;
  reason: string;
  recommended_action: string;
}

export const MaintenancePage: React.FC = () => {
  const toast = useToast();
  const [records, setRecords] = useState<MaintenanceRecord[]>([]);
  const [computers, setComputers] = useState<Computer[]>([]);
  const [recurring, setRecurring] = useState<RecurringItem[]>([]);
  const [recommendations, setRecommendations] = useState<Recommendation[]>([]);
  const [methodology, setMethodology] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [typeFilter, setTypeFilter] = useState('');

  const [modalOpen, setModalOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState({
    computer_id: '',
    maintenance_type: 'PREVENTIVE',
    diagnosis: '',
    repair_description: '',
    replaced_components: '',
    repair_cost: '0',
    repair_date: new Date().toISOString().slice(0, 10),
    next_scheduled_date: '',
    status: 'COMPLETED',
    resolution_remarks: '',
  });

  const load = useCallback(async () => {
    try {
      setError('');
      const [recRes, pcRes, rfRes, rmRes] = await Promise.all([
        api.get<MaintenanceRecord[]>('/maintenance', { search, maintenance_type: typeFilter }),
        api.get<Computer[]>('/computers'),
        api.get<RecurringItem[]>('/maintenance/recurring-faults'),
        api.get<{ methodology: string; recommendations: Recommendation[] }>('/maintenance/recommendations'),
      ]);
      setRecords(recRes);
      setComputers(pcRes);
      setRecurring(rfRes);
      setMethodology(rmRes.methodology);
      setRecommendations(rmRes.recommendations);
      if (!form.computer_id && pcRes[0]) {
        setForm((f) => ({ ...f, computer_id: String(pcRes[0].id) }));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load maintenance logbook.');
    } finally {
      setLoading(false);
    }
  }, [search, typeFilter, form.computer_id]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.post('/maintenance', {
        ...form,
        computer_id: Number(form.computer_id),
        repair_cost: Number(form.repair_cost || 0),
        next_scheduled_date: form.next_scheduled_date || null,
      });
      toast.success('Maintenance entry recorded.');
      setModalOpen(false);
      await load();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Failed to record maintenance.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Digital Maintenance Logbook"
        subtitle="Corrective & preventive repair logs, recurring fault detection, and rule-based inspection alerts."
        actions={
          <Button onClick={() => setModalOpen(true)}>
            <Plus className="h-4 w-4" />
            Log Maintenance
          </Button>
        }
      />

      {/* Recurring & Rule-Based Recommendations */}
      <div className="grid gap-5 lg:grid-cols-2">
        <Card className="p-5">
          <div className="mb-3 flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 text-rose-600" />
            <h2 className="text-sm font-bold">Recurring Fault Detection</h2>
          </div>
          {recurring.length === 0 ? (
            <p className="text-xs text-ink-secondary">No computers have reached recurring fault thresholds.</p>
          ) : (
            <div className="space-y-2.5">
              {recurring.map((r) => (
                <div
                  key={r.computer_id}
                  className="flex items-center justify-between rounded-xl border border-line bg-canvas/50 p-3 text-xs dark:border-line-dark dark:bg-surface-elevated"
                >
                  <div>
                    <span className="font-mono font-bold text-rose-700 dark:text-rose-300">
                      {r.computer_code}
                    </span>{' '}
                    <span className="text-ink-secondary">· {r.lab_name}</span>
                    <div className="mt-0.5 text-ink-secondary">
                      Top category: <strong>{r.top_category}</strong>
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="font-bold">{r.complaint_count} faults</div>
                    {r.needs_inspection && <StatusBadge status="CRITICAL" className="mt-1" />}
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card className="p-5">
          <div className="mb-1 flex items-center gap-2">
            <Lightbulb className="h-4 w-4 text-gold-dark dark:text-gold" />
            <h2 className="text-sm font-bold">Rule-Based Maintenance Recommendations</h2>
          </div>
          <p className="mb-3 text-[11px] text-ink-secondary">{methodology}</p>
          {recommendations.length === 0 ? (
            <p className="text-xs text-ink-secondary">All workstations are within healthy maintenance thresholds.</p>
          ) : (
            <div className="space-y-2.5 max-h-56 overflow-y-auto pr-1">
              {recommendations.map((rec, i) => (
                <div
                  key={i}
                  className="rounded-xl border border-line bg-canvas/50 p-3 text-xs dark:border-line-dark dark:bg-surface-elevated"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono font-bold">{rec.computer_code}</span>
                    <StatusBadge status={rec.priority} />
                  </div>
                  <p className="mt-1 text-ink-secondary">{rec.reason}</p>
                  <p className="mt-1 font-medium text-emerald-primary dark:text-gold">
                    {rec.recommended_action}
                  </p>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>

      {/* Filters & Logbook Table */}
      <Card className="p-4">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <InputField
            label="Search Logbook"
            placeholder="Diagnosis, repair notes, replaced components..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <SelectField
            label="Maintenance Type"
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value)}
          >
            <option value="">All Types</option>
            <option value="CORRECTIVE">Corrective</option>
            <option value="PREVENTIVE">Preventive</option>
          </SelectField>
        </div>
      </Card>

      {error && <ErrorBanner message={error} onRetry={load} />}
      {loading ? (
        <LoadingSkeleton rows={5} />
      ) : records.length === 0 ? (
        <EmptyState title="No maintenance records" description="Record a preventive or corrective task to build history." />
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-line bg-canvas/70 text-xs font-semibold uppercase text-ink-secondary dark:border-line-dark dark:bg-surface-elevated">
                <tr>
                  <th className="px-4 py-3">Computer</th>
                  <th className="px-4 py-3">Type</th>
                  <th className="px-4 py-3">Diagnosis &amp; Action</th>
                  <th className="px-4 py-3">Parts Replaced</th>
                  <th className="px-4 py-3">Technician</th>
                  <th className="px-4 py-3">Date</th>
                  <th className="px-4 py-3 text-right">Cost</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line dark:divide-line-dark">
                {records.map((m) => (
                  <tr key={m.id} className="hover:bg-canvas/40 dark:hover:bg-surface-elevated/40">
                    <td className="px-4 py-3">
                      <div className="font-mono text-xs font-bold">{m.computer_code}</div>
                      <div className="text-[11px] text-ink-secondary">{m.laboratory_name}</div>
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={m.maintenance_type} />
                    </td>
                    <td className="px-4 py-3 text-xs">
                      <div className="font-semibold">{m.diagnosis}</div>
                      <div className="text-ink-secondary">{m.repair_description}</div>
                    </td>
                    <td className="px-4 py-3 text-xs text-ink-secondary">{m.replaced_components || '—'}</td>
                    <td className="px-4 py-3 text-xs">{m.technician_name}</td>
                    <td className="px-4 py-3 text-xs">
                      {m.repair_date}
                      {m.next_scheduled_date && (
                        <div className="text-[10px] text-emerald-primary dark:text-gold">
                          Next: {m.next_scheduled_date}
                        </div>
                      )}
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-xs font-semibold">
                      ${m.repair_cost.toFixed(2)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title="Record Maintenance Activity">
        <form onSubmit={handleCreate} className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <SelectField
              label="Computer"
              required
              value={form.computer_id}
              onChange={(e) => setForm({ ...form, computer_id: e.target.value })}
            >
              {computers.map((pc) => (
                <option key={pc.id} value={pc.id}>
                  {pc.computer_code} — {pc.laboratory_name}
                </option>
              ))}
            </SelectField>
            <SelectField
              label="Type"
              value={form.maintenance_type}
              onChange={(e) => setForm({ ...form, maintenance_type: e.target.value })}
            >
              <option value="PREVENTIVE">Preventive</option>
              <option value="CORRECTIVE">Corrective</option>
            </SelectField>
          </div>
          <InputField
            label="Diagnosis"
            required
            placeholder="e.g., Scheduled quarterly dust cleaning & OS patch"
            value={form.diagnosis}
            onChange={(e) => setForm({ ...form, diagnosis: e.target.value })}
          />
          <TextareaField
            label="Repair / Work Description"
            required
            value={form.repair_description}
            onChange={(e) => setForm({ ...form, repair_description: e.target.value })}
          />
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <InputField
              label="Replaced Components"
              placeholder="Comma-separated"
              value={form.replaced_components}
              onChange={(e) => setForm({ ...form, replaced_components: e.target.value })}
            />
            <InputField
              label="Cost ($)"
              type="number"
              min="0"
              step="0.01"
              value={form.repair_cost}
              onChange={(e) => setForm({ ...form, repair_cost: e.target.value })}
            />
            <InputField
              label="Repair Date"
              type="date"
              required
              value={form.repair_date}
              onChange={(e) => setForm({ ...form, repair_date: e.target.value })}
            />
          </div>
          <InputField
            label="Next Scheduled Preventive Date (Optional)"
            type="date"
            value={form.next_scheduled_date}
            onChange={(e) => setForm({ ...form, next_scheduled_date: e.target.value })}
          />
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={saving}>
              <Wrench className="h-4 w-4" />
              Save Record
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
