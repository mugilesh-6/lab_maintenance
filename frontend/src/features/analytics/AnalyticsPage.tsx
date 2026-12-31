import React, { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Card, ErrorBanner, LoadingSkeleton, PageHeader, StatusBadge } from '@/components/ui';
import { api } from '@/services/api';

interface AnalyticsOverview {
  lab_health: Array<{
    lab_id: number;
    lab_code: string;
    lab_name: string;
    score: number;
    category: string;
    available: number;
    faulty: number;
    total_computers: number;
  }>;
  technician_performance: Array<{
    technician_id: number;
    name: string;
    active_assignments: number;
    completed_repairs: number;
    avg_rating: number;
    total_repair_cost: number;
  }>;
  severity_breakdown: Array<{ severity: string; count: number }>;
  recurring_faults: Array<{
    computer_id: number;
    computer_code: string;
    lab_name: string;
    complaint_count: number;
    top_category: string;
  }>;
}

const SEV_COLORS: Record<string, string> = {
  LOW: '#1D5B49',
  MEDIUM: '#C6A76A',
  HIGH: '#D97706',
  CRITICAL: '#DC2626',
};

export const AnalyticsPage: React.FC = () => {
  const [data, setData] = useState<AnalyticsOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = async () => {
    try {
      setError('');
      const res = await api.get<AnalyticsOverview>('/analytics/overview');
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load analytics.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  if (loading) {
    return (
      <div className="space-y-6">
        <PageHeader title="Operational Analytics" />
        <LoadingSkeleton rows={6} />
      </div>
    );
  }
  if (error || !data) return <ErrorBanner message={error || 'No data'} onRetry={load} />;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Operational Analytics & Performance"
        subtitle="Laboratory health benchmarking, severity distributions, technician throughput, and repair costs."
      />

      <div className="grid gap-5 lg:grid-cols-2">
        <Card className="p-5">
          <h2 className="mb-4 text-base font-bold">Laboratory Health Scores (%)</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.lab_health}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E4E7E1" />
                <XAxis dataKey="lab_code" tick={{ fontSize: 11, fill: '#718078' }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: '#718078' }} />
                <Tooltip />
                <Bar dataKey="score" name="Health %" fill="#1D5B49" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="p-5">
          <h2 className="mb-4 text-base font-bold">Complaint Severity Breakdown</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={data.severity_breakdown}
                  dataKey="count"
                  nameKey="severity"
                  cx="50%"
                  cy="50%"
                  innerRadius={52}
                  outerRadius={88}
                  paddingAngle={3}
                  label
                >
                  {data.severity_breakdown.map((entry) => (
                    <Cell key={entry.severity} fill={SEV_COLORS[entry.severity] || '#718078'} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      <Card className="overflow-hidden">
        <div className="border-b border-line px-5 py-4 dark:border-line-dark">
          <h2 className="text-base font-bold">Technician Performance &amp; Cost Metrics</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-line bg-canvas/70 text-xs font-semibold uppercase text-ink-secondary dark:border-line-dark dark:bg-surface-elevated">
              <tr>
                <th className="px-4 py-3">Technician</th>
                <th className="px-4 py-3">Active Jobs</th>
                <th className="px-4 py-3">Completed Repairs</th>
                <th className="px-4 py-3">Avg Rating</th>
                <th className="px-4 py-3 text-right">Total Repair Cost</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line dark:divide-line-dark">
              {data.technician_performance.map((t) => (
                <tr key={t.technician_id}>
                  <td className="px-4 py-3 font-semibold">{t.name}</td>
                  <td className="px-4 py-3">{t.active_assignments}</td>
                  <td className="px-4 py-3">{t.completed_repairs}</td>
                  <td className="px-4 py-3 font-semibold text-gold-dark dark:text-gold">
                    {t.avg_rating > 0 ? `${t.avg_rating.toFixed(1)} / 5` : '—'}
                  </td>
                  <td className="px-4 py-3 text-right font-mono text-xs">
                    ${t.total_repair_cost.toFixed(2)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Card className="overflow-hidden">
        <div className="border-b border-line px-5 py-4 dark:border-line-dark">
          <h2 className="text-base font-bold">Laboratory Health Breakdown</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-line bg-canvas/70 text-xs font-semibold uppercase text-ink-secondary dark:border-line-dark dark:bg-surface-elevated">
              <tr>
                <th className="px-4 py-3">Lab</th>
                <th className="px-4 py-3">Available / Total</th>
                <th className="px-4 py-3">Faulty</th>
                <th className="px-4 py-3">Score</th>
                <th className="px-4 py-3">Category</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line dark:divide-line-dark">
              {data.lab_health.map((l) => (
                <tr key={l.lab_id}>
                  <td className="px-4 py-3">
                    <span className="font-mono text-xs font-bold">{l.lab_code}</span> — {l.lab_name}
                  </td>
                  <td className="px-4 py-3 text-xs">
                    {l.available} / {l.total_computers}
                  </td>
                  <td className="px-4 py-3 text-xs font-semibold text-rose-600">{l.faulty}</td>
                  <td className="px-4 py-3 font-bold text-emerald-primary dark:text-gold">{l.score}%</td>
                  <td className="px-4 py-3">
                    <StatusBadge status={l.category} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
};
