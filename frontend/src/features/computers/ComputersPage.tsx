import React, { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { History, LayoutGrid, List, Plus, QrCode } from 'lucide-react';
import { ComputerGrid, ComputerStatusLegend } from '@/components/ComputerGrid';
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
import type { Complaint, Computer, Laboratory, MaintenanceRecord } from '@/types';
import { COMPUTER_STATUSES, formatDateTime, humanizeEnum } from '@/utils/format';

export const ComputersPage: React.FC = () => {
  const { user } = useAuth();
  const canManage = user?.role === 'ADMIN' || user?.role === 'LAB_ASSISTANT';
  const toast = useToast();
  const [searchParams] = useSearchParams();

  const [computers, setComputers] = useState<Computer[]>([]);
  const [labs, setLabs] = useState<Laboratory[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [viewMode, setViewMode] = useState<'grid' | 'table'>('grid');
  const [labFilter, setLabFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [search, setSearch] = useState(searchParams.get('q') || '');
  const [sort, setSort] = useState('code_asc');

  const [createOpen, setCreateOpen] = useState(false);
  const [selectedPc, setSelectedPc] = useState<Computer | null>(null);
  const [historyData, setHistoryData] = useState<{
    complaints: Complaint[];
    maintenance_records: MaintenanceRecord[];
  } | null>(null);
  const [newStatus, setNewStatus] = useState('AVAILABLE');
  const [saving, setSaving] = useState(false);

  const [form, setForm] = useState({
    computer_code: '',
    name: '',
    laboratory_id: '',
    ip_address: '',
    processor: 'Intel Core i7-13700',
    ram: '16 GB DDR4',
    operating_system: 'Ubuntu 24.04 / Windows 11',
    status: 'AVAILABLE',
    notes: '',
  });

  const load = useCallback(async () => {
    try {
      setError('');
      const [labsRes, pcsRes] = await Promise.all([
        api.get<Laboratory[]>('/laboratories'),
        api.get<Computer[]>('/computers', {
          laboratory_id: labFilter,
          status: statusFilter,
          search,
          sort,
        }),
      ]);
      setLabs(labsRes);
      setComputers(pcsRes);
      if (!form.laboratory_id && labsRes[0]) {
        setForm((f) => ({ ...f, laboratory_id: String(labsRes[0].id) }));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load computers.');
    } finally {
      setLoading(false);
    }
  }, [labFilter, statusFilter, search, sort, form.laboratory_id]);

  useEffect(() => {
    void load();
  }, [load]);

  useLiveUpdates((evt) => {
    if (evt.event === 'computer_updated' || evt.event === 'complaint_updated') {
      void load();
    }
  });

  const openDetails = async (pc: Computer) => {
    setSelectedPc(pc);
    setNewStatus(pc.status);
    setHistoryData(null);
    try {
      const h = await api.get<{ complaints: Complaint[]; maintenance_records: MaintenanceRecord[] }>(
        `/computers/${pc.id}/history`
      );
      setHistoryData(h);
    } catch {
      // ignore
    }
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.post('/computers', {
        ...form,
        laboratory_id: Number(form.laboratory_id),
      });
      toast.success(`Added workstation ${form.computer_code.toUpperCase()}.`);
      setCreateOpen(false);
      setForm({ ...form, computer_code: '', name: '', ip_address: '', notes: '' });
      await load();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Could not add computer.');
    } finally {
      setSaving(false);
    }
  };

  const handleStatusUpdate = async () => {
    if (!selectedPc) return;
    setSaving(true);
    try {
      const updated = await api.patch<Computer>(`/computers/${selectedPc.id}/status`, {
        status: newStatus,
      });
      setSelectedPc(updated);
      toast.success(`${updated.computer_code} updated to ${humanizeEnum(updated.status)}.`);
      await load();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Failed to update status.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Computer Inventory & Live Status"
        subtitle="Inspect hardware specs, visual availability grid, QR identifiers, and complete repair histories."
        actions={
          <>
            <div className="flex overflow-hidden rounded-lg border border-line bg-surface dark:border-line-dark dark:bg-surface-elevated">
              <button
                type="button"
                onClick={() => setViewMode('grid')}
                className={`p-2 ${viewMode === 'grid' ? 'bg-emerald-primary text-white' : 'text-ink-secondary'}`}
                aria-label="Grid view"
              >
                <LayoutGrid className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={() => setViewMode('table')}
                className={`p-2 ${viewMode === 'table' ? 'bg-emerald-primary text-white' : 'text-ink-secondary'}`}
                aria-label="Table view"
              >
                <List className="h-4 w-4" />
              </button>
            </div>
            {canManage && (
              <Button onClick={() => setCreateOpen(true)}>
                <Plus className="h-4 w-4" />
                Add Computer
              </Button>
            )}
          </>
        }
      />

      <Card className="p-4">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
          <InputField
            label="Search"
            placeholder="PC ID, name, IP, OS..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <SelectField
            label="Laboratory"
            value={labFilter}
            onChange={(e) => setLabFilter(e.target.value)}
          >
            <option value="">All Laboratories</option>
            {labs.map((l) => (
              <option key={l.id} value={l.id}>
                {l.lab_code} — {l.name}
              </option>
            ))}
          </SelectField>
          <SelectField
            label="Status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
          >
            <option value="">All Statuses</option>
            {COMPUTER_STATUSES.map((st) => (
              <option key={st} value={st}>
                {humanizeEnum(st)}
              </option>
            ))}
          </SelectField>
          <SelectField label="Sort By" value={sort} onChange={(e) => setSort(e.target.value)}>
            <option value="code_asc">Computer ID (A → Z)</option>
            <option value="code_desc">Computer ID (Z → A)</option>
            <option value="status">Status</option>
            <option value="recent">Recently Updated</option>
          </SelectField>
        </div>
        <div className="mt-4 border-t border-line pt-3 dark:border-line-dark">
          <ComputerStatusLegend />
        </div>
      </Card>

      {error && <ErrorBanner message={error} onRetry={load} />}
      {loading ? (
        <LoadingSkeleton rows={6} />
      ) : computers.length === 0 ? (
        <EmptyState
          title="No computers found"
          description="No workstations match the current search or filter settings."
        />
      ) : viewMode === 'grid' ? (
        <Card className="p-5">
          <ComputerGrid computers={computers} onSelect={openDetails} />
        </Card>
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-line bg-canvas/70 text-xs font-semibold uppercase tracking-wide text-ink-secondary dark:border-line-dark dark:bg-surface-elevated">
                <tr>
                  <th className="px-4 py-3">Computer ID</th>
                  <th className="px-4 py-3">Laboratory</th>
                  <th className="px-4 py-3">IP Address</th>
                  <th className="px-4 py-3">Specs</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Faults</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line dark:divide-line-dark">
                {computers.map((pc) => (
                  <tr key={pc.id} className="hover:bg-canvas/40 dark:hover:bg-surface-elevated/40">
                    <td className="px-4 py-3">
                      <div className="font-mono text-xs font-bold text-emerald-primary dark:text-gold">
                        {pc.computer_code}
                      </div>
                      <div className="text-xs text-ink-secondary">{pc.name}</div>
                    </td>
                    <td className="px-4 py-3 text-xs">{pc.laboratory_name}</td>
                    <td className="px-4 py-3 font-mono text-xs">{pc.ip_address || '—'}</td>
                    <td className="px-4 py-3 text-xs text-ink-secondary">
                      {pc.processor || '—'} · {pc.ram || '—'}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={pc.status} />
                    </td>
                    <td className="px-4 py-3 text-xs">
                      {pc.active_complaints} active / {pc.total_complaints} total
                    </td>
                    <td className="px-4 py-3 text-right">
                      <Button size="sm" variant="secondary" onClick={() => openDetails(pc)}>
                        Details
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {/* Details & Repair History Modal */}
      <Modal
        open={Boolean(selectedPc)}
        onClose={() => setSelectedPc(null)}
        title={selectedPc ? `${selectedPc.computer_code} — ${selectedPc.name}` : ''}
        subtitle={
          selectedPc
            ? `${selectedPc.laboratory_name} · ${selectedPc.building}, ${selectedPc.floor}`
            : ''
        }
        size="xl"
      >
        {selectedPc && (
          <div className="space-y-5">
            <div className="grid grid-cols-1 gap-5 md:grid-cols-3">
              <div className="space-y-2 md:col-span-2">
                <div className="grid grid-cols-2 gap-3 rounded-xl border border-line bg-canvas/50 p-4 text-xs dark:border-line-dark dark:bg-surface-elevated">
                  <div>
                    <span className="text-ink-secondary">IP Address</span>
                    <div className="font-mono font-semibold">{selectedPc.ip_address || '—'}</div>
                  </div>
                  <div>
                    <span className="text-ink-secondary">Status Source</span>
                    <div className="font-semibold">{humanizeEnum(selectedPc.last_status_source)}</div>
                  </div>
                  <div>
                    <span className="text-ink-secondary">Processor</span>
                    <div className="font-semibold">{selectedPc.processor || '—'}</div>
                  </div>
                  <div>
                    <span className="text-ink-secondary">RAM</span>
                    <div className="font-semibold">{selectedPc.ram || '—'}</div>
                  </div>
                  <div className="col-span-2">
                    <span className="text-ink-secondary">Operating System</span>
                    <div className="font-semibold">{selectedPc.operating_system || '—'}</div>
                  </div>
                </div>

                {canManage && (
                  <div className="flex flex-wrap items-end gap-3 rounded-xl border border-line p-4 dark:border-line-dark">
                    <div className="flex-1 min-w-[180px]">
                      <SelectField
                        label="Update Workstation Status"
                        value={newStatus}
                        onChange={(e) => setNewStatus(e.target.value)}
                      >
                        {COMPUTER_STATUSES.map((st) => (
                          <option key={st} value={st}>
                            {humanizeEnum(st)}
                          </option>
                        ))}
                      </SelectField>
                    </div>
                    <Button onClick={handleStatusUpdate} loading={saving}>
                      Apply Status
                    </Button>
                  </div>
                )}
              </div>

              <div className="flex flex-col items-center justify-center rounded-xl border border-line bg-white p-4 text-center dark:border-line-dark dark:bg-surface-elevated">
                <img
                  src={`/api/v1/qr/computer/${selectedPc.id}/image`}
                  alt={`QR code for ${selectedPc.computer_code}`}
                  className="h-32 w-32 rounded-lg border border-line bg-white p-1"
                />
                <div className="mt-2 flex items-center gap-1 text-xs font-semibold">
                  <QrCode className="h-3.5 w-3.5 text-emerald-primary dark:text-gold" />
                  Scan to report fault
                </div>
                <a
                  href={`/api/v1/qr/computer/${selectedPc.id}/image?download=true`}
                  className="mt-2 text-xs font-semibold text-emerald-primary hover:underline dark:text-gold"
                >
                  Download PNG
                </a>
              </div>
            </div>

            <div>
              <h3 className="mb-2 flex items-center gap-2 text-sm font-bold">
                <History className="h-4 w-4 text-gold" />
                Complete Repair &amp; Complaint History
              </h3>
              {!historyData ? (
                <LoadingSkeleton rows={2} />
              ) : (
                <div className="grid gap-4 md:grid-cols-2">
                  <div className="rounded-xl border border-line p-3 dark:border-line-dark">
                    <div className="mb-2 text-xs font-bold uppercase text-ink-secondary">
                      Complaints ({historyData.complaints.length})
                    </div>
                    {historyData.complaints.length === 0 ? (
                      <p className="text-xs text-ink-secondary">No complaints recorded.</p>
                    ) : (
                      <div className="space-y-2 text-xs">
                        {historyData.complaints.map((c) => (
                          <div key={c.id} className="rounded-lg bg-canvas/70 p-2.5 dark:bg-surface-elevated">
                            <div className="flex items-center justify-between gap-2">
                              <span className="font-mono font-bold">{c.reference_code}</span>
                              <StatusBadge status={c.status} />
                            </div>
                            <p className="mt-1 font-medium">{c.title}</p>
                            <p className="text-[11px] text-ink-secondary">{formatDateTime(c.created_at)}</p>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                  <div className="rounded-xl border border-line p-3 dark:border-line-dark">
                    <div className="mb-2 text-xs font-bold uppercase text-ink-secondary">
                      Maintenance Logs ({historyData.maintenance_records.length})
                    </div>
                    {historyData.maintenance_records.length === 0 ? (
                      <p className="text-xs text-ink-secondary">No maintenance logs recorded.</p>
                    ) : (
                      <div className="space-y-2 text-xs">
                        {historyData.maintenance_records.map((m) => (
                          <div key={m.id} className="rounded-lg bg-canvas/70 p-2.5 dark:bg-surface-elevated">
                            <div className="flex items-center justify-between gap-2">
                              <span className="font-semibold">{m.repair_date}</span>
                              <StatusBadge status={m.maintenance_type} />
                            </div>
                            <p className="mt-1">{m.diagnosis}</p>
                            <p className="text-[11px] text-ink-secondary">
                              {m.technician_name} · ${m.repair_cost.toFixed(2)}
                            </p>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              )}
            </div>
          </div>
        )}
      </Modal>

      {/* Add Computer Modal */}
      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Add Computer to Inventory">
        <form onSubmit={handleCreate} className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <InputField
              label="Computer ID"
              required
              placeholder="CS-A-PC09"
              value={form.computer_code}
              onChange={(e) => setForm({ ...form, computer_code: e.target.value })}
            />
            <SelectField
              label="Laboratory"
              required
              value={form.laboratory_id}
              onChange={(e) => setForm({ ...form, laboratory_id: e.target.value })}
            >
              {labs.map((l) => (
                <option key={l.id} value={l.id}>
                  {l.lab_code} — {l.name}
                </option>
              ))}
            </SelectField>
          </div>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <InputField
              label="Display Name"
              required
              placeholder="Algorithms Workstation 09"
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
            />
            <InputField
              label="IP Address"
              placeholder="10.24.1.29"
              value={form.ip_address}
              onChange={(e) => setForm({ ...form, ip_address: e.target.value })}
            />
          </div>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <InputField
              label="Processor"
              value={form.processor}
              onChange={(e) => setForm({ ...form, processor: e.target.value })}
            />
            <InputField
              label="RAM"
              value={form.ram}
              onChange={(e) => setForm({ ...form, ram: e.target.value })}
            />
            <SelectField
              label="Initial Status"
              value={form.status}
              onChange={(e) => setForm({ ...form, status: e.target.value })}
            >
              {COMPUTER_STATUSES.map((st) => (
                <option key={st} value={st}>
                  {humanizeEnum(st)}
                </option>
              ))}
            </SelectField>
          </div>
          <InputField
            label="Operating System"
            value={form.operating_system}
            onChange={(e) => setForm({ ...form, operating_system: e.target.value })}
          />
          <TextareaField
            label="Notes"
            value={form.notes}
            onChange={(e) => setForm({ ...form, notes: e.target.value })}
          />
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={saving}>
              Save Workstation
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
