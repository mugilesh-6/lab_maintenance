import React, { useCallback, useEffect, useState } from 'react';
import { Building2, Edit2, Plus, Trash2 } from 'lucide-react';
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
  TextareaField,
} from '@/components/ui';
import { useAuth } from '@/hooks/useAuth';
import { useToast } from '@/hooks/useToast';
import { api } from '@/services/api';
import type { Laboratory } from '@/types';

export const LaboratoriesPage: React.FC = () => {
  const { user } = useAuth();
  const isAdmin = user?.role === 'ADMIN';
  const toast = useToast();

  const [labs, setLabs] = useState<Laboratory[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [buildingFilter, setBuildingFilter] = useState('');
  const [floorFilter, setFloorFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Laboratory | null>(null);
  const [saving, setSaving] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<Laboratory | null>(null);

  const [form, setForm] = useState({
    lab_code: '',
    name: '',
    building: '',
    floor: '',
    capacity: '24',
    status: 'ACTIVE',
    description: '',
  });

  const load = useCallback(async () => {
    try {
      setError('');
      const res = await api.get<Laboratory[]>('/laboratories', {
        building: buildingFilter,
        floor: floorFilter,
        status: statusFilter,
      });
      setLabs(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load laboratories.');
    } finally {
      setLoading(false);
    }
  }, [buildingFilter, floorFilter, statusFilter]);

  useEffect(() => {
    void load();
  }, [load]);

  const openCreate = () => {
    setEditing(null);
    setForm({ lab_code: '', name: '', building: '', floor: '', capacity: '24', status: 'ACTIVE', description: '' });
    setModalOpen(true);
  };

  const openEdit = (lab: Laboratory) => {
    setEditing(lab);
    setForm({
      lab_code: lab.lab_code,
      name: lab.name,
      building: lab.building,
      floor: lab.floor,
      capacity: String(lab.capacity),
      status: lab.status,
      description: lab.description || '',
    });
    setModalOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const payload = {
        ...form,
        capacity: Number(form.capacity),
      };
      if (editing) {
        await api.put(`/laboratories/${editing.id}`, payload);
        toast.success(`Updated ${editing.lab_code}.`);
      } else {
        await api.post('/laboratories', payload);
        toast.success(`Created laboratory ${form.lab_code.toUpperCase()}.`);
      }
      setModalOpen(false);
      await load();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Failed to save laboratory.');
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    try {
      const res = await api.delete<{ message: string }>(`/laboratories/${deleteTarget.id}`);
      toast.info(res.message);
      setDeleteTarget(null);
      await load();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Action failed.');
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Laboratory Management"
        subtitle="Configure campus buildings, floors, workstation capacities, and live health scores."
        actions={
          isAdmin && (
            <Button onClick={openCreate}>
              <Plus className="h-4 w-4" />
              Add Laboratory
            </Button>
          )
        }
      />

      <Card className="p-4">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <InputField
            label="Filter by Building"
            placeholder="e.g., Turing Block"
            value={buildingFilter}
            onChange={(e) => setBuildingFilter(e.target.value)}
          />
          <InputField
            label="Filter by Floor"
            placeholder="e.g., 2nd Floor"
            value={floorFilter}
            onChange={(e) => setFloorFilter(e.target.value)}
          />
          <SelectField
            label="Status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
          >
            <option value="">All Statuses</option>
            <option value="ACTIVE">Active</option>
            <option value="MAINTENANCE">Maintenance</option>
            <option value="CLOSED">Closed</option>
            <option value="INACTIVE">Inactive</option>
          </SelectField>
        </div>
      </Card>

      {error && <ErrorBanner message={error} onRetry={load} />}
      {loading ? (
        <LoadingSkeleton rows={5} />
      ) : labs.length === 0 ? (
        <EmptyState
          title="No laboratories found"
          description="Try adjusting your filters or create a new laboratory."
        />
      ) : (
        <div className="grid gap-5 md:grid-cols-2 xl:grid-cols-3">
          {labs.map((lab) => (
            <Card key={lab.id} className="flex flex-col p-5 transition-shadow hover:shadow-card-hover">
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-start gap-3">
                  <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-emerald-soft text-emerald-primary dark:bg-emerald-primary/20 dark:text-gold">
                    <Building2 className="h-5 w-5" />
                  </div>
                  <div>
                    <div className="font-mono text-xs font-bold text-gold-dark dark:text-gold">
                      {lab.lab_code}
                    </div>
                    <h3 className="text-base font-bold">{lab.name}</h3>
                    <p className="text-xs text-ink-secondary dark:text-ink-dark-secondary">
                      {lab.building} · {lab.floor}
                    </p>
                  </div>
                </div>
                <StatusBadge status={lab.status} />
              </div>

              {lab.description && (
                <p className="mt-3 text-xs leading-relaxed text-ink-secondary dark:text-ink-dark-secondary">
                  {lab.description}
                </p>
              )}

              <div className="mt-4 grid grid-cols-3 gap-2 rounded-xl border border-line bg-canvas/60 p-3 text-center text-xs dark:border-line-dark dark:bg-surface-elevated">
                <div>
                  <div className="text-base font-bold text-emerald-primary dark:text-emerald-300">
                    {lab.available_computers}
                  </div>
                  <div className="text-[10px] text-ink-secondary">Available</div>
                </div>
                <div>
                  <div className="text-base font-bold text-rose-600">{lab.faulty_computers}</div>
                  <div className="text-[10px] text-ink-secondary">Faulty</div>
                </div>
                <div>
                  <div className="text-base font-bold">{lab.total_computers}/{lab.capacity}</div>
                  <div className="text-[10px] text-ink-secondary">Deployed</div>
                </div>
              </div>

              <div className="mt-4 flex items-center justify-between border-t border-line pt-3 text-xs dark:border-line-dark">
                <span className="font-semibold">
                  Health: <span className="text-emerald-primary dark:text-gold">{lab.health_score}%</span>
                </span>
                {isAdmin && (
                  <div className="flex items-center gap-1.5">
                    <Button size="sm" variant="ghost" onClick={() => openEdit(lab)}>
                      <Edit2 className="h-3.5 w-3.5" />
                      Edit
                    </Button>
                    <Button size="sm" variant="ghost" onClick={() => setDeleteTarget(lab)}>
                      <Trash2 className="h-3.5 w-3.5 text-rose-600" />
                    </Button>
                  </div>
                )}
              </div>
            </Card>
          ))}
        </div>
      )}

      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editing ? `Edit ${editing.lab_code}` : 'Create Laboratory'}
      >
        <form onSubmit={handleSave} className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <InputField
              label="Lab Code"
              required
              disabled={Boolean(editing)}
              placeholder="CS-LAB-E"
              value={form.lab_code}
              onChange={(e) => setForm({ ...form, lab_code: e.target.value })}
            />
            <InputField
              label="Capacity"
              type="number"
              min={1}
              max={500}
              required
              value={form.capacity}
              onChange={(e) => setForm({ ...form, capacity: e.target.value })}
            />
          </div>
          <InputField
            label="Laboratory Name"
            required
            placeholder="Embedded Systems Lab"
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
          />
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <InputField
              label="Building"
              required
              placeholder="Turing Block"
              value={form.building}
              onChange={(e) => setForm({ ...form, building: e.target.value })}
            />
            <InputField
              label="Floor"
              required
              placeholder="1st Floor"
              value={form.floor}
              onChange={(e) => setForm({ ...form, floor: e.target.value })}
            />
            <SelectField
              label="Status"
              value={form.status}
              onChange={(e) => setForm({ ...form, status: e.target.value })}
            >
              <option value="ACTIVE">Active</option>
              <option value="MAINTENANCE">Maintenance</option>
              <option value="CLOSED">Closed</option>
              <option value="INACTIVE">Inactive</option>
            </SelectField>
          </div>
          <TextareaField
            label="Description"
            value={form.description}
            onChange={(e) => setForm({ ...form, description: e.target.value })}
          />
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={saving}>
              {editing ? 'Save Changes' : 'Create Lab'}
            </Button>
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        danger
        title="Remove / Deactivate Laboratory"
        message={`If '${deleteTarget?.name}' has computers assigned, it will be safely marked INACTIVE to protect inventory and maintenance history. Continue?`}
        confirmLabel="Confirm"
        onCancel={() => setDeleteTarget(null)}
        onConfirm={handleDelete}
      />
    </div>
  );
};
