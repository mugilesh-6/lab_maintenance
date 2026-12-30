import React, { useCallback, useEffect, useState } from 'react';
import { Megaphone, Plus, Trash2 } from 'lucide-react';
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
import { useToast } from '@/hooks/useToast';
import { api } from '@/services/api';
import type { Announcement, Laboratory } from '@/types';
import { formatDateTime, humanizeEnum } from '@/utils/format';

export const AnnouncementsPage: React.FC = () => {
  const { user } = useAuth();
  const canManage = user?.role === 'ADMIN' || user?.role === 'LAB_ASSISTANT';
  const toast = useToast();

  const [items, setItems] = useState<Announcement[]>([]);
  const [labs, setLabs] = useState<Laboratory[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [modalOpen, setModalOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState({
    title: '',
    content: '',
    category: 'GENERAL',
    status: 'PUBLISHED',
    target_role: 'ALL',
    laboratory_id: '',
  });

  const load = useCallback(async () => {
    try {
      setError('');
      const [annRes, labRes] = await Promise.all([
        api.get<Announcement[]>('/announcements'),
        api.get<Laboratory[]>('/laboratories'),
      ]);
      setItems(annRes);
      setLabs(labRes);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load announcements.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.post('/announcements', {
        ...form,
        laboratory_id: form.laboratory_id ? Number(form.laboratory_id) : null,
      });
      toast.success('Announcement published.');
      setModalOpen(false);
      setForm({ title: '', content: '', category: 'GENERAL', status: 'PUBLISHED', target_role: 'ALL', laboratory_id: '' });
      await load();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Could not publish announcement.');
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id: number) => {
    try {
      await api.delete(`/announcements/${id}`);
      toast.info('Announcement deleted.');
      await load();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Delete failed.');
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Announcement Centre"
        subtitle="Scheduled maintenance notices, lab closures, and important campus updates."
        actions={
          canManage && (
            <Button onClick={() => setModalOpen(true)}>
              <Plus className="h-4 w-4" />
              New Announcement
            </Button>
          )
        }
      />

      {error && <ErrorBanner message={error} onRetry={load} />}
      {loading ? (
        <LoadingSkeleton rows={4} />
      ) : items.length === 0 ? (
        <EmptyState title="No announcements" description="No active announcements have been published yet." />
      ) : (
        <div className="space-y-4">
          {items.map((a) => (
            <Card key={a.id} className="p-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="flex items-start gap-3">
                  <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-gold-soft text-gold-dark dark:bg-gold/15 dark:text-gold">
                    <Megaphone className="h-5 w-5" />
                  </div>
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-base font-bold">{a.title}</h3>
                      <StatusBadge status={a.category} />
                      {canManage && <StatusBadge status={a.status} />}
                    </div>
                    <p className="mt-1 text-xs text-ink-secondary">
                      Posted by {a.created_by_name} · Audience: {humanizeEnum(a.target_role)}
                      {a.laboratory_name ? ` · ${a.laboratory_name}` : ''} · {formatDateTime(a.created_at)}
                    </p>
                  </div>
                </div>
                {user?.role === 'ADMIN' && (
                  <Button size="sm" variant="ghost" onClick={() => handleDelete(a.id)}>
                    <Trash2 className="h-4 w-4 text-rose-600" />
                  </Button>
                )}
              </div>
              <p className="mt-3 text-sm leading-relaxed text-ink-secondary dark:text-ink-dark-secondary">
                {a.content}
              </p>
            </Card>
          ))}
        </div>
      )}

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title="Publish Announcement">
        <form onSubmit={handleCreate} className="space-y-4">
          <InputField
            label="Title"
            required
            value={form.title}
            onChange={(e) => setForm({ ...form, title: e.target.value })}
          />
          <TextareaField
            label="Message Content"
            required
            value={form.content}
            onChange={(e) => setForm({ ...form, content: e.target.value })}
          />
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <SelectField label="Category" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
              <option value="GENERAL">General</option>
              <option value="MAINTENANCE">Maintenance</option>
              <option value="LAB_CLOSURE">Lab Closure</option>
              <option value="URGENT">Urgent</option>
            </SelectField>
            <SelectField label="Target Role" value={form.target_role} onChange={(e) => setForm({ ...form, target_role: e.target.value })}>
              <option value="ALL">All Users</option>
              <option value="STUDENT">Students</option>
              <option value="LAB_ASSISTANT">Lab Assistants</option>
              <option value="TECHNICIAN">Technicians</option>
              <option value="ADMIN">Administrators</option>
            </SelectField>
            <SelectField label="Laboratory (Optional)" value={form.laboratory_id} onChange={(e) => setForm({ ...form, laboratory_id: e.target.value })}>
              <option value="">Campus-wide</option>
              {labs.map((l) => (
                <option key={l.id} value={l.id}>
                  {l.lab_code}
                </option>
              ))}
            </SelectField>
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={saving}>
              Publish
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
