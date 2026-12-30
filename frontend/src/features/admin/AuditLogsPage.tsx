import React, { useCallback, useEffect, useState } from 'react';
import { ShieldCheck } from 'lucide-react';
import {
  Card,
  EmptyState,
  ErrorBanner,
  InputField,
  LoadingSkeleton,
  PageHeader,
  SelectField,
  StatusBadge,
} from '@/components/ui';
import { api } from '@/services/api';
import type { AuditLog } from '@/types';
import { formatDateTime } from '@/utils/format';

export const AuditLogsPage: React.FC = () => {
  const [logs, setLogs] = useState<AuditLog[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [actionFilter, setActionFilter] = useState('');
  const [entityFilter, setEntityFilter] = useState('');

  const load = useCallback(async () => {
    try {
      setError('');
      const res = await api.get<AuditLog[]>('/analytics/audit-logs', {
        action: actionFilter,
        entity_type: entityFilter,
        limit: 150,
      });
      setLogs(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load audit logs.');
    } finally {
      setLoading(false);
    }
  }, [actionFilter, entityFilter]);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Security & Operations Audit Trail"
        subtitle="Immutable record of authentications, complaint mutations, assignments, reservations, and admin actions."
      />

      <Card className="p-4">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <InputField
            label="Filter by Action"
            placeholder="e.g., COMPLAINT, RESERVATION, LOGIN"
            value={actionFilter}
            onChange={(e) => setActionFilter(e.target.value)}
          />
          <SelectField
            label="Entity Type"
            value={entityFilter}
            onChange={(e) => setEntityFilter(e.target.value)}
          >
            <option value="">All Entities</option>
            <option value="USER">User</option>
            <option value="LABORATORY">Laboratory</option>
            <option value="COMPUTER">Computer</option>
            <option value="COMPLAINT">Complaint</option>
            <option value="ASSIGNMENT">Assignment</option>
            <option value="RESERVATION">Reservation</option>
            <option value="MAINTENANCE">Maintenance</option>
            <option value="ANNOUNCEMENT">Announcement</option>
          </SelectField>
        </div>
      </Card>

      {error && <ErrorBanner message={error} onRetry={load} />}
      {loading ? (
        <LoadingSkeleton rows={6} />
      ) : logs.length === 0 ? (
        <EmptyState title="No audit logs" description="No entries match the selected criteria." />
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-line bg-canvas/70 text-xs font-semibold uppercase text-ink-secondary dark:border-line-dark dark:bg-surface-elevated">
                <tr>
                  <th className="px-4 py-3">Timestamp</th>
                  <th className="px-4 py-3">Actor</th>
                  <th className="px-4 py-3">Action</th>
                  <th className="px-4 py-3">Entity</th>
                  <th className="px-4 py-3">Summary</th>
                  <th className="px-4 py-3">IP</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line dark:divide-line-dark">
                {logs.map((l) => (
                  <tr key={l.id} className="text-xs">
                    <td className="whitespace-nowrap px-4 py-3 text-ink-secondary">
                      {formatDateTime(l.created_at)}
                    </td>
                    <td className="px-4 py-3 font-semibold">{l.user_name || 'System'}</td>
                    <td className="px-4 py-3">
                      <span className="inline-flex items-center gap-1 font-mono text-[11px] font-semibold text-emerald-primary dark:text-gold">
                        <ShieldCheck className="h-3 w-3" />
                        {l.action}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={l.entity_type} />
                      {l.entity_id && (
                        <span className="ml-1.5 font-mono text-[10px] text-ink-secondary">
                          #{l.entity_id}
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-ink-secondary">{l.summary}</td>
                    <td className="px-4 py-3 font-mono text-[11px] text-ink-secondary">
                      {l.ip_address || '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
};
