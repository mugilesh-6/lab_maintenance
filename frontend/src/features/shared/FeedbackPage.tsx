import React, { useEffect, useState } from 'react';
import { Star } from 'lucide-react';
import { Card, EmptyState, ErrorBanner, LoadingSkeleton, PageHeader } from '@/components/ui';
import { api } from '@/services/api';
import type { FeedbackItem } from '@/types';
import { formatDateTime } from '@/utils/format';

interface TechRatingStat {
  technician_id: number;
  technician_name: string;
  feedback_count: number;
  average_rating: number;
}

export const FeedbackPage: React.FC = () => {
  const [items, setItems] = useState<FeedbackItem[]>([]);
  const [stats, setStats] = useState<TechRatingStat[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = async () => {
    try {
      setError('');
      const [fbList, stList] = await Promise.all([
        api.get<FeedbackItem[]>('/feedback'),
        api.get<TechRatingStat[]>('/feedback/stats'),
      ]);
      setItems(fbList);
      setStats(stList);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load repair feedback.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Student Repair Feedback"
        subtitle="Post-resolution quality ratings (1–5 stars) and technician satisfaction statistics."
      />

      {error && <ErrorBanner message={error} onRetry={load} />}
      {loading ? (
        <LoadingSkeleton rows={4} />
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="space-y-4 lg:col-span-2">
            {items.length === 0 ? (
              <EmptyState
                title="No feedback submitted yet"
                description="Feedback can be submitted inside any RESOLVED or CLOSED complaint."
              />
            ) : (
              items.map((fb) => (
                <Card key={fb.id} className="p-5">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-1 text-gold">
                      {Array.from({ length: 5 }).map((_, i) => (
                        <Star
                          key={i}
                          className={`h-4 w-4 ${i < fb.rating ? 'fill-current' : 'text-line dark:text-line-dark'}`}
                        />
                      ))}
                      <span className="ml-1.5 text-xs font-bold text-ink dark:text-ink-dark">
                        {fb.rating}/5
                      </span>
                    </div>
                    <span className="text-xs text-ink-secondary">{formatDateTime(fb.created_at)}</span>
                  </div>
                  <p className="mt-2 text-sm text-ink-secondary dark:text-ink-dark-secondary">
                    {fb.comments || 'No written comment provided.'}
                  </p>
                  <p className="mt-2 text-xs text-ink-secondary">
                    Student: <strong>{fb.student_name}</strong>
                    {fb.technician_name ? ` · Technician: ${fb.technician_name}` : ''}
                  </p>
                </Card>
              ))
            )}
          </div>

          <Card className="h-fit p-5">
            <h2 className="mb-3 text-sm font-bold">Technician Satisfaction</h2>
            {stats.length === 0 ? (
              <p className="text-xs text-ink-secondary">No rated repairs yet.</p>
            ) : (
              <div className="space-y-3">
                {stats.map((s) => (
                  <div
                    key={s.technician_id}
                    className="flex items-center justify-between rounded-lg bg-canvas/70 px-3 py-2.5 text-xs dark:bg-surface-elevated"
                  >
                    <div>
                      <div className="font-semibold">{s.technician_name}</div>
                      <div className="text-[11px] text-ink-secondary">{s.feedback_count} review(s)</div>
                    </div>
                    <div className="flex items-center gap-1 font-bold text-gold-dark dark:text-gold">
                      <Star className="h-3.5 w-3.5 fill-current" />
                      {s.average_rating.toFixed(1)}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      )}
    </div>
  );
};
