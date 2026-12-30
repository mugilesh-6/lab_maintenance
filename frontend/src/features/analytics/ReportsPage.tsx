import React, { useState } from 'react';
import {
  Building2,
  CalendarClock,
  ClipboardList,
  Download,
  Monitor,
  Users,
  Wrench,
} from 'lucide-react';
import { Button, Card, PageHeader } from '@/components/ui';
import { useToast } from '@/hooks/useToast';
import { downloadCsvReport } from '@/services/api';

const REPORT_TYPES = [
  {
    key: 'computers',
    title: 'Computer Inventory',
    desc: 'All registered workstations with lab assignment, IP address, specs, status, and status source.',
    icon: <Monitor className="h-5 w-5" />,
  },
  {
    key: 'complaints',
    title: 'Fault Reports',
    desc: 'Complete complaint register with categories, severities, escalation flags, QR indicators, and resolution times.',
    icon: <ClipboardList className="h-5 w-5" />,
  },
  {
    key: 'maintenance',
    title: 'Maintenance History',
    desc: 'Corrective and preventive repair logs including diagnosis, replaced parts, and repair costs.',
    icon: <Wrench className="h-5 w-5" />,
  },
  {
    key: 'technicians',
    title: 'Technician Workload',
    desc: 'Active, pending, and completed assignments across all registered technicians.',
    icon: <Users className="h-5 w-5" />,
  },
  {
    key: 'reservations',
    title: 'Reservation History',
    desc: 'Student booking records with time slots, purposes, and completion/cancellation states.',
    icon: <CalendarClock className="h-5 w-5" />,
  },
  {
    key: 'availability',
    title: 'Laboratory Availability',
    desc: 'Current capacity utilization, fault counts, and calculated health percentage per lab.',
    icon: <Building2 className="h-5 w-5" />,
  },
];

export const ReportsPage: React.FC = () => {
  const toast = useToast();
  const [busyKey, setBusyKey] = useState<string | null>(null);

  const handleExport = async (key: string, title: string) => {
    setBusyKey(key);
    try {
      await downloadCsvReport(key);
      toast.success(`Exported ${title} CSV report.`);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Export failed.');
    } finally {
      setBusyKey(null);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="CSV Report Exports"
        subtitle="Generate live, audit-ready CSV exports pulled directly from PostgreSQL 16."
      />
      <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
        {REPORT_TYPES.map((rep) => (
          <Card key={rep.key} className="flex flex-col justify-between p-5">
            <div>
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-soft text-emerald-primary dark:bg-emerald-primary/20 dark:text-gold">
                {rep.icon}
              </div>
              <h3 className="mt-4 text-base font-bold">{rep.title}</h3>
              <p className="mt-1.5 text-xs leading-relaxed text-ink-secondary dark:text-ink-dark-secondary">
                {rep.desc}
              </p>
            </div>
            <Button
              variant="secondary"
              size="sm"
              className="mt-5 w-full"
              loading={busyKey === rep.key}
              onClick={() => handleExport(rep.key, rep.title)}
            >
              <Download className="h-4 w-4" />
              Export CSV
            </Button>
          </Card>
        ))}
      </div>
    </div>
  );
};
