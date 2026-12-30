import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  CalendarClock,
  CheckCircle2,
  ClipboardList,
  Info,
  Monitor,
  ShieldAlert,
  Wrench,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { ComputerGrid, ComputerStatusLegend } from '@/components/ComputerGrid';
import {
  Button,
  Card,
  EmptyState,
  ErrorBanner,
  LoadingSkeleton,
  PageHeader,
  StatCard,
  StatusBadge,
} from '@/components/ui';
import { useAuth } from '@/hooks/useAuth';
import { useLiveUpdates } from '@/hooks/useLiveUpdates';
import { useToast } from '@/hooks/useToast';
import { api } from '@/services/api';
import type { Computer, DashboardSummary, Laboratory } from '@/types';
import { formatDateTime, humanizeEnum } from '@/utils/format';

export const LiveDashboardPage: React.FC = () => {
  const { user } = useAuth();
  const toast = useToast();
  const [selectedLabId, setSelectedLabId] = useState<string>('');
  const [labs, setLabs] = useState<Laboratory[]>([]);
  const [computers, setComputers] = useState<Computer[]>([]);
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [escalating, setEscalating] = useState(false);

  const fetchData = useCallback(async () => {
    try {
      setError('');
      const labParam = selectedLabId ? { laboratory_id: selectedLabId } : undefined;
      const [labsRes, sumRes, compsRes] = await Promise.all([
        api.get<Laboratory[]>('/laboratories'),
        api.get<DashboardSummary>('/analytics/dashboard', labParam),
        api.get<Computer[]>('/computers', labParam),
      ]);
      setLabs(labsRes);
      setSummary(sumRes);
      setComputers(compsRes);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load dashboard metrics.');
    } finally {
      setLoading(false);
    }
  }, [selectedLabId]);

  useEffect(() => {
    void fetchData();
  }, [fetchData]);

  // Real-time refresh when any computer, complaint, or reservation updates
  useLiveUpdates(() => {
    void fetchData();
  });

  const handleRunEscalation = async () => {
    setEscalating(true);
    try {
      const res = await api.post<{ message: string; escalated_count: number }>('/complaints/escalations/run');
      toast.info(res.message);
      await fetchData();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Failed to run SLA escalation check.');
    } finally {
      setEscalating(false);
    }
  };

  if (loading && !summary) {
    return (
      <div className="space-y-6">
        <PageHeader title="Live Lab Dashboard" subtitle="Loading real-time PostgreSQL telemetry..." />
        <LoadingSkeleton rows={6} />
      </div>
    );
  }

  if (error && !summary) {
    return <ErrorBanner message={error} onRetry={fetchData} />;
  }

  const t = summary?.totals;
  const h = summary?.health;
  const isStaff = user?.role === 'ADMIN' || user?.role === 'LAB_ASSISTANT';
  const isStudent = user?.role === 'STUDENT';

  return (
    <div className="space-y-6">
      <PageHeader
        title={
          user?.role === 'ADMIN'
            ? 'Administrator Live Dashboard'
            : user?.role === 'LAB_ASSISTANT'
              ? 'Lab Assistant Operations Center'
              : user?.role === 'TECHNICIAN'
                ? 'Technician Service Console'
                : `Welcome, ${user?.full_name.split(' ')[0]}`
        }
        subtitle="Real-time workstation availability, fault workflows, and maintenance status across campus labs."
        actions={
          <>
            <select
              value={selectedLabId}
              onChange={(e) => setSelectedLabId(e.target.value)}
              className="lp-input !w-auto min-w-[200px]"
              aria-label="Filter by laboratory"
            >
              <option value="">All Laboratories</option>
              {labs.map((lab) => (
                <option key={lab.id} value={lab.id}>
                  {lab.lab_code} — {lab.name}
                </option>
              ))}
            </select>
            {isStaff && (
              <Button variant="gold" size="sm" onClick={handleRunEscalation} loading={escalating}>
                <ShieldAlert className="h-4 w-4" />
                Run SLA Check
              </Button>
            )}
            {isStudent && (
              <Link to="/student/report" className="lp-btn-primary !py-2 !text-xs">
                Report Fault
              </Link>
            )}
          </>
        }
      />

      {/* Transparent Status Notice */}
      <div className="flex items-start gap-2.5 rounded-xl border border-gold/35 bg-gold-soft/45 px-4 py-2.5 text-xs text-ink-secondary dark:border-gold/25 dark:bg-gold/10 dark:text-ink-dark-secondary">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-gold-dark dark:text-gold" />
        <span>{summary?.status_source_notice}</span>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-6">
        <StatCard
          label="Total Systems"
          value={t?.total_computers ?? 0}
          hint={`${t?.total_labs ?? 0} active labs`}
          icon={<Monitor className="h-5 w-5" />}
          tone="slate"
        />
        <StatCard
          label="Available"
          value={t?.available_computers ?? 0}
          hint="Ready to reserve"
          icon={<CheckCircle2 className="h-5 w-5" />}
          tone="emerald"
        />
        <StatCard
          label="Occupied"
          value={t?.occupied_computers ?? 0}
          hint="In active use"
          icon={<Activity className="h-5 w-5" />}
          tone="blue"
        />
        <StatCard
          label="Faulty"
          value={t?.faulty_computers ?? 0}
          hint="Needs repair"
          icon={<AlertTriangle className="h-5 w-5" />}
          tone="red"
        />
        <StatCard
          label="Maintenance"
          value={t?.under_maintenance ?? 0}
          hint={`${t?.offline_computers ?? 0} offline`}
          icon={<Wrench className="h-5 w-5" />}
          tone="amber"
        />
        <StatCard
          label="Lab Health"
          value={`${h?.score ?? 100}%`}
          hint={humanizeEnum(h?.category)}
          icon={<ShieldAlert className="h-5 w-5" />}
          tone={h && h.score >= 85 ? 'emerald' : h && h.score >= 65 ? 'amber' : 'red'}
        />
      </div>

      {/* Secondary Row */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard
          label={isStudent ? 'My Complaints' : 'Total Complaints'}
          value={isStudent ? (t?.my_complaints ?? 0) : (t?.total_complaints ?? 0)}
          hint={`${t?.pending_complaints ?? 0} pending active`}
          icon={<ClipboardList className="h-5 w-5" />}
          tone="gold"
        />
        <StatCard
          label="Resolved Tickets"
          value={t?.resolved_complaints ?? 0}
          hint={`Avg rating ${t?.avg_feedback_rating || 0}/5`}
          icon={<CheckCircle2 className="h-5 w-5" />}
          tone="emerald"
        />
        <StatCard
          label={isStudent ? 'My Reservations' : 'Active Bookings'}
          value={isStudent ? (t?.my_reservations ?? 0) : (t?.active_reservations ?? 0)}
          hint="PostgreSQL locked slots"
          icon={<CalendarClock className="h-5 w-5" />}
          tone="blue"
        />
        <StatCard
          label={isStaff ? 'Pending Assignments' : 'Escalated Overdue'}
          value={isStaff ? (t?.pending_assignments ?? 0) : (t?.escalated_complaints ?? 0)}
          hint={`${t?.escalated_complaints ?? 0} overdue SLA`}
          icon={<AlertTriangle className="h-5 w-5" />}
          tone={t && t.escalated_complaints > 0 ? 'red' : 'emerald'}
        />
      </div>

      {/* Visual Computer Grid */}
      <Card className="p-5">
        <div className="mb-4 flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
          <div>
            <h2 className="text-base font-bold">Live Workstation Grid</h2>
            <p className="text-xs text-ink-secondary dark:text-ink-dark-secondary">
              Automatically updates via WebSocket whenever status changes occur.
            </p>
          </div>
          <ComputerStatusLegend />
        </div>
        {computers.length === 0 ? (
          <EmptyState
            title="No computers found"
            description="No active workstations match the selected laboratory filter."
          />
        ) : (
          <ComputerGrid computers={computers} />
        )}
        {h?.formula && (
          <p className="mt-4 border-t border-line pt-3 font-mono text-[11px] text-ink-secondary dark:border-line-dark dark:text-ink-dark-secondary">
            Health Formula: {h.formula}
          </p>
        )}
      </Card>

      {/* Charts */}
      <div className="grid gap-5 lg:grid-cols-2">
        <Card className="p-5">
          <h2 className="mb-4 text-base font-bold">7-Day Complaint Trend</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={summary?.trends || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E4E7E1" />
                <XAxis dataKey="date" tick={{ fontSize: 11, fill: '#718078' }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#718078' }} />
                <Tooltip />
                <Area
                  type="monotone"
                  dataKey="reported"
                  name="Reported"
                  stroke="#C6A76A"
                  fill="#C6A76A"
                  fillOpacity={0.22}
                  strokeWidth={2}
                />
                <Area
                  type="monotone"
                  dataKey="resolved"
                  name="Resolved"
                  stroke="#1D5B49"
                  fill="#1D5B49"
                  fillOpacity={0.2}
                  strokeWidth={2}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="p-5">
          <h2 className="mb-4 text-base font-bold">Faults by Category</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={summary?.categories || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E4E7E1" />
                <XAxis dataKey="category" tick={{ fontSize: 11, fill: '#718078' }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#718078' }} />
                <Tooltip />
                <Bar dataKey="count" name="Complaints" fill="#1D5B49" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Recent Activity */}
      <div className="grid gap-5 lg:grid-cols-2">
        <Card className="p-5">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-base font-bold">Recent Complaints</h2>
            <Link
              to={
                user?.role === 'ADMIN'
                  ? '/admin/complaints'
                  : user?.role === 'LAB_ASSISTANT'
                    ? '/assistant/complaints'
                    : user?.role === 'TECHNICIAN'
                      ? '/technician/assignments'
                      : '/student/complaints'
              }
              className="text-xs font-semibold text-emerald-primary hover:underline dark:text-gold"
            >
              View all
            </Link>
          </div>
          {!summary?.recent_complaints?.length ? (
            <EmptyState title="No complaints" description="No recent fault reports found." />
          ) : (
            <div className="divide-y divide-line dark:divide-line-dark">
              {summary.recent_complaints.map((c) => (
                <div key={c.id} className="flex items-center justify-between gap-3 py-3 text-sm">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs font-bold text-emerald-primary dark:text-gold">
                        {c.reference_code}
                      </span>
                      <span className="truncate font-semibold">{c.title}</span>
                    </div>
                    <div className="mt-0.5 text-xs text-ink-secondary dark:text-ink-dark-secondary">
                      {c.computer_code} · {humanizeEnum(c.category)} · {formatDateTime(c.created_at)}
                    </div>
                  </div>
                  <div className="flex shrink-0 items-center gap-1.5">
                    {c.is_escalated && <StatusBadge status="OVERDUE" />}
                    <StatusBadge status={c.status} />
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card className="p-5">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-base font-bold">Recent Maintenance Activities</h2>
          </div>
          {!summary?.recent_maintenance?.length ? (
            <EmptyState title="No maintenance logs" description="No maintenance records yet." />
          ) : (
            <div className="divide-y divide-line dark:divide-line-dark">
              {summary.recent_maintenance.map((m) => (
                <div key={m.id} className="flex items-center justify-between gap-3 py-3 text-sm">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs font-bold">{m.computer_code}</span>
                      <span className="truncate font-medium">{m.diagnosis}</span>
                    </div>
                    <div className="mt-0.5 text-xs text-ink-secondary dark:text-ink-dark-secondary">
                      {m.technician_name} · {m.repair_date} · ${m.repair_cost.toFixed(2)}
                    </div>
                  </div>
                  <StatusBadge status={m.maintenance_type} />
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
};
