import React, { useCallback, useEffect, useState } from 'react';
import { Plus, Power } from 'lucide-react';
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
} from '@/components/ui';
import { useAuth } from '@/hooks/useAuth';
import { useToast } from '@/hooks/useToast';
import { api } from '@/services/api';
import type { User } from '@/types';
import { formatDateTime, humanizeEnum } from '@/utils/format';

export const UsersPage: React.FC = () => {
  const { user: currentUser } = useAuth();
  const toast = useToast();
  const [users, setUsers] = useState<User[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [roleFilter, setRoleFilter] = useState('');
  const [search, setSearch] = useState('');

  const [createOpen, setCreateOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState({
    full_name: '',
    email: '',
    phone: '+15551112222',
    password: '',
    role: 'TECHNICIAN',
    department: '',
    specialization: '',
  });

  const load = useCallback(async () => {
    try {
      setError('');
      const list = await api.get<User[]>('/users', { role: roleFilter, search });
      setUsers(list);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load users.');
    } finally {
      setLoading(false);
    }
  }, [roleFilter, search]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleToggle = async (u: User) => {
    try {
      await api.post(`/users/${u.id}/toggle-active`);
      toast.success(`${u.full_name} ${u.is_active ? 'deactivated' : 'activated'}.`);
      await load();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Action failed.');
    }
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.post('/users', form);
      toast.success(`Created account for ${form.email}.`);
      setCreateOpen(false);
      setForm({ full_name: '', email: '', phone: '+15551112222', password: '', role: 'TECHNICIAN', department: '', specialization: '' });
      await load();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Could not create user.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="User Management"
        subtitle="Provision staff accounts, inspect role assignments, and activate or deactivate access."
        actions={
          <Button onClick={() => setCreateOpen(true)}>
            <Plus className="h-4 w-4" />
            Add User
          </Button>
        }
      />

      <Card className="p-4">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <InputField
            label="Search Users"
            placeholder="Name, email, department, ID..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <SelectField label="Role" value={roleFilter} onChange={(e) => setRoleFilter(e.target.value)}>
            <option value="">All Roles</option>
            <option value="STUDENT">Student</option>
            <option value="LAB_ASSISTANT">Lab Assistant</option>
            <option value="TECHNICIAN">Technician</option>
            <option value="ADMIN">Administrator</option>
          </SelectField>
        </div>
      </Card>

      {error && <ErrorBanner message={error} onRetry={load} />}
      {loading ? (
        <LoadingSkeleton rows={5} />
      ) : users.length === 0 ? (
        <EmptyState title="No users found" description="Try clearing your filters." />
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-line bg-canvas/70 text-xs font-semibold uppercase text-ink-secondary dark:border-line-dark dark:bg-surface-elevated">
                <tr>
                  <th className="px-4 py-3">User</th>
                  <th className="px-4 py-3">Role</th>
                  <th className="px-4 py-3">Phone</th>
                  <th className="px-4 py-3">Department</th>
                  <th className="px-4 py-3">Last Login</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line dark:divide-line-dark">
                {users.map((u) => (
                  <tr key={u.id}>
                    <td className="px-4 py-3">
                      <div className="font-semibold">{u.full_name}</div>
                      <div className="text-xs text-ink-secondary">{u.email}</div>
                    </td>
                    <td className="px-4 py-3 text-xs font-semibold">{humanizeEnum(u.role)}</td>
                    <td className="px-4 py-3 font-mono text-xs">{u.phone}</td>
                    <td className="px-4 py-3 text-xs text-ink-secondary">{u.department || '—'}</td>
                    <td className="px-4 py-3 text-xs text-ink-secondary">{formatDateTime(u.last_login_at)}</td>
                    <td className="px-4 py-3">
                      <StatusBadge status={u.is_active ? 'ACTIVE' : 'OFFLINE'} />
                    </td>
                    <td className="px-4 py-3 text-right">
                      {u.id !== currentUser?.id && (
                        <Button size="sm" variant="secondary" onClick={() => handleToggle(u)}>
                          <Power className="h-3.5 w-3.5" />
                          {u.is_active ? 'Deactivate' : 'Activate'}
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

      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Provision User Account">
        <form onSubmit={handleCreate} className="space-y-4">
          <InputField
            label="Full Name"
            required
            value={form.full_name}
            onChange={(e) => setForm({ ...form, full_name: e.target.value })}
          />
          <InputField
            label="Email"
            type="email"
            required
            value={form.email}
            onChange={(e) => setForm({ ...form, email: e.target.value })}
          />
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <InputField
              label="Phone"
              required
              value={form.phone}
              onChange={(e) => setForm({ ...form, phone: e.target.value })}
            />
            <SelectField label="Role" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
              <option value="TECHNICIAN">Technician</option>
              <option value="LAB_ASSISTANT">Lab Assistant</option>
              <option value="STUDENT">Student</option>
              <option value="ADMIN">Administrator</option>
            </SelectField>
          </div>
          <InputField
            label="Temporary Password"
            type="password"
            required
            placeholder="Min 8 chars, Aa1@"
            value={form.password}
            onChange={(e) => setForm({ ...form, password: e.target.value })}
          />
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <InputField
              label="Department"
              value={form.department}
              onChange={(e) => setForm({ ...form, department: e.target.value })}
            />
            <InputField
              label="Specialization"
              value={form.specialization}
              onChange={(e) => setForm({ ...form, specialization: e.target.value })}
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={saving}>
              Create Account
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
