import React, { useCallback, useEffect, useState } from 'react';
import { AlertTriangle, Plus } from 'lucide-react';
import {
  Button,
  Card,
  EmptyState,
  ErrorBanner,
  InputField,
  LoadingSkeleton,
  Modal,
  PageHeader,
  StatusBadge,
} from '@/components/ui';
import { useAuth } from '@/hooks/useAuth';
import { useToast } from '@/hooks/useToast';
import { api } from '@/services/api';
import type { SparePart } from '@/types';

export const SparePartsPage: React.FC = () => {
  const { user } = useAuth();
  const canEdit = user?.role === 'ADMIN' || user?.role === 'TECHNICIAN';
  const toast = useToast();

  const [parts, setParts] = useState<SparePart[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [lowOnly, setLowOnly] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState({
    part_code: '',
    name: '',
    category: 'Peripherals',
    quantity: '10',
    min_threshold: '4',
    unit_cost: '0',
    supplier: '',
  });

  const load = useCallback(async () => {
    try {
      setError('');
      const res = await api.get<SparePart[]>('/maintenance/spare-parts', {
        low_stock_only: lowOnly || undefined,
      });
      setParts(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load spare parts.');
    } finally {
      setLoading(false);
    }
  }, [lowOnly]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleAdjust = async (part: SparePart, delta: number) => {
    const nextQty = Math.max(0, part.quantity + delta);
    try {
      await api.put(`/maintenance/spare-parts/${part.id}`, { quantity: nextQty });
      toast.success(`Updated ${part.part_code} stock to ${nextQty}.`);
      await load();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Stock update failed.');
    }
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.post('/maintenance/spare-parts', {
        ...form,
        quantity: Number(form.quantity),
        min_threshold: Number(form.min_threshold),
        unit_cost: Number(form.unit_cost),
      });
      toast.success(`Added ${form.part_code.toUpperCase()}.`);
      setModalOpen(false);
      setForm({ part_code: '', name: '', category: 'Peripherals', quantity: '10', min_threshold: '4', unit_cost: '0', supplier: '' });
      await load();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Could not add spare part.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Spare Parts Inventory"
        subtitle="Track replacement hardware quantities, unit costs, and low-stock procurement alerts."
        actions={
          <>
            <label className="flex cursor-pointer items-center gap-2 rounded-lg border border-line bg-surface px-3 py-2 text-xs font-semibold dark:border-line-dark dark:bg-surface-elevated">
              <input
                type="checkbox"
                checked={lowOnly}
                onChange={(e) => setLowOnly(e.target.checked)}
              />
              <AlertTriangle className="h-3.5 w-3.5 text-amber-600" />
              Low Stock Only
            </label>
            {canEdit && (
              <Button onClick={() => setModalOpen(true)}>
                <Plus className="h-4 w-4" />
                Add Part
              </Button>
            )}
          </>
        }
      />

      {error && <ErrorBanner message={error} onRetry={load} />}
      {loading ? (
        <LoadingSkeleton rows={5} />
      ) : parts.length === 0 ? (
        <EmptyState title="No spare parts" description="No inventory items match the selected filter." />
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-line bg-canvas/70 text-xs font-semibold uppercase text-ink-secondary dark:border-line-dark dark:bg-surface-elevated">
                <tr>
                  <th className="px-4 py-3">Part Code</th>
                  <th className="px-4 py-3">Component</th>
                  <th className="px-4 py-3">Category</th>
                  <th className="px-4 py-3">Supplier</th>
                  <th className="px-4 py-3">Unit Cost</th>
                  <th className="px-4 py-3">Stock</th>
                  {canEdit && <th className="px-4 py-3 text-right">Adjust</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-line dark:divide-line-dark">
                {parts.map((p) => (
                  <tr key={p.id}>
                    <td className="px-4 py-3 font-mono text-xs font-bold">{p.part_code}</td>
                    <td className="px-4 py-3 font-semibold">{p.name}</td>
                    <td className="px-4 py-3 text-xs text-ink-secondary">{p.category}</td>
                    <td className="px-4 py-3 text-xs text-ink-secondary">{p.supplier || '—'}</td>
                    <td className="px-4 py-3 font-mono text-xs">${p.unit_cost.toFixed(2)}</td>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2">
                        <span className="font-bold">{p.quantity}</span>
                        {p.is_low_stock ? (
                          <StatusBadge status="CRITICAL" />
                        ) : (
                          <StatusBadge status="AVAILABLE" />
                        )}
                      </div>
                    </td>
                    {canEdit && (
                      <td className="px-4 py-3 text-right">
                        <div className="inline-flex gap-1.5">
                          <Button size="sm" variant="secondary" onClick={() => handleAdjust(p, -1)}>
                            -1
                          </Button>
                          <Button size="sm" variant="secondary" onClick={() => handleAdjust(p, 1)}>
                            +1
                          </Button>
                        </div>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title="Add Spare Part">
        <form onSubmit={handleCreate} className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <InputField
              label="Part Code"
              required
              placeholder="SP-HDMI-01"
              value={form.part_code}
              onChange={(e) => setForm({ ...form, part_code: e.target.value })}
            />
            <InputField
              label="Category"
              required
              value={form.category}
              onChange={(e) => setForm({ ...form, category: e.target.value })}
            />
          </div>
          <InputField
            label="Component Name"
            required
            placeholder="HDMI 2.0 Cable (2m)"
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
          />
          <div className="grid grid-cols-3 gap-3">
            <InputField
              label="Quantity"
              type="number"
              min="0"
              required
              value={form.quantity}
              onChange={(e) => setForm({ ...form, quantity: e.target.value })}
            />
            <InputField
              label="Min Threshold"
              type="number"
              min="0"
              required
              value={form.min_threshold}
              onChange={(e) => setForm({ ...form, min_threshold: e.target.value })}
            />
            <InputField
              label="Unit Cost ($)"
              type="number"
              min="0"
              step="0.01"
              required
              value={form.unit_cost}
              onChange={(e) => setForm({ ...form, unit_cost: e.target.value })}
            />
          </div>
          <InputField
            label="Supplier"
            value={form.supplier}
            onChange={(e) => setForm({ ...form, supplier: e.target.value })}
          />
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={saving}>
              Save Part
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
