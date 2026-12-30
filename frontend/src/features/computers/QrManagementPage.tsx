import React, { useCallback, useEffect, useState } from 'react';
import { Download, ExternalLink, Printer } from 'lucide-react';
import { Button, Card, EmptyState, ErrorBanner, LoadingSkeleton, PageHeader } from '@/components/ui';
import { api } from '@/services/api';
import type { Laboratory } from '@/types';

interface QrSheetItem {
  computer_id: number;
  computer_code: string;
  computer_name: string;
  laboratory_name: string;
  laboratory_code: string;
  building: string;
  floor: string;
  qr_token: string;
  qr_url: string;
  image_url: string;
  download_url: string;
}

export const QrManagementPage: React.FC = () => {
  const [items, setItems] = useState<QrSheetItem[]>([]);
  const [labs, setLabs] = useState<Laboratory[]>([]);
  const [labFilter, setLabFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    try {
      setError('');
      const [labsRes, sheet] = await Promise.all([
        api.get<Laboratory[]>('/laboratories'),
        api.get<QrSheetItem[]>('/qr/sheet', { laboratory_id: labFilter }),
      ]);
      setLabs(labsRes);
      setItems(sheet);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load QR codes.');
    } finally {
      setLoading(false);
    }
  }, [labFilter]);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div className="space-y-6">
      <div className="no-print">
        <PageHeader
          title="QR Code Management"
          subtitle="Download individual QR stickers or print entire laboratory sheets for monitor bezels."
          actions={
            <>
              <select
                value={labFilter}
                onChange={(e) => setLabFilter(e.target.value)}
                className="lp-input !w-auto min-w-[200px]"
              >
                <option value="">All Laboratories</option>
                {labs.map((l) => (
                  <option key={l.id} value={l.id}>
                    {l.lab_code} — {l.name}
                  </option>
                ))}
              </select>
              <Button onClick={() => window.print()}>
                <Printer className="h-4 w-4" />
                Print Sheet
              </Button>
            </>
          }
        />
      </div>

      {error && <ErrorBanner message={error} onRetry={load} />}
      {loading ? (
        <LoadingSkeleton rows={6} />
      ) : items.length === 0 ? (
        <EmptyState title="No QR codes" description="Add computers to a laboratory to generate QR labels." />
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {items.map((item) => (
            <Card key={item.computer_id} className="break-inside-avoid flex flex-col items-center p-5 text-center">
              <div className="text-[10px] font-bold uppercase tracking-[0.16em] text-gold-dark dark:text-gold">
                LabPulse · Scan to Report Fault
              </div>
              <img
                src={item.image_url}
                alt={`QR for ${item.computer_code}`}
                className="my-3 h-40 w-40 rounded-xl border border-line bg-white p-2"
              />
              <div className="font-mono text-base font-bold text-ink dark:text-ink-dark">
                {item.computer_code}
              </div>
              <div className="mt-0.5 text-xs text-ink-secondary dark:text-ink-dark-secondary">
                {item.laboratory_name}
              </div>
              <div className="text-[11px] text-ink-secondary">
                {item.building}, {item.floor}
              </div>
              <div className="no-print mt-4 flex w-full gap-2">
                <a
                  href={item.download_url}
                  className="lp-btn-secondary flex-1 !py-1.5 !text-xs"
                >
                  <Download className="h-3.5 w-3.5" />
                  PNG
                </a>
                <a
                  href={`/qr/${item.qr_token}`}
                  target="_blank"
                  rel="noreferrer"
                  className="lp-btn-primary flex-1 !py-1.5 !text-xs"
                >
                  <ExternalLink className="h-3.5 w-3.5" />
                  Open
                </a>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
};
