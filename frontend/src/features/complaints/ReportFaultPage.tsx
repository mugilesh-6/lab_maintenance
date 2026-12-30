import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { QrCode, Upload } from 'lucide-react';
import {
  Button,
  Card,
  ErrorBanner,
  InputField,
  PageHeader,
  SelectField,
  TextareaField,
} from '@/components/ui';
import { useToast } from '@/hooks/useToast';
import { api } from '@/services/api';
import type { Computer, Laboratory } from '@/types';
import { FAULT_CATEGORIES, SEVERITIES, humanizeEnum } from '@/utils/format';

export const ReportFaultPage: React.FC = () => {
  const navigate = useNavigate();
  const toast = useToast();

  const [labs, setLabs] = useState<Laboratory[]>([]);
  const [computers, setComputers] = useState<Computer[]>([]);
  const [labId, setLabId] = useState('');
  const [computerId, setComputerId] = useState('');
  const [category, setCategory] = useState('MONITOR');
  const [severity, setSeverity] = useState('MEDIUM');
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    void api.get<Laboratory[]>('/laboratories').then(setLabs);
  }, []);

  useEffect(() => {
    void api.get<Computer[]>('/computers', { laboratory_id: labId }).then((list) => {
      setComputers(list);
      if (list.length > 0 && !list.some((c) => String(c.id) === computerId)) {
        setComputerId(String(list[0].id));
      }
    });
  }, [labId, computerId]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (!computerId) {
      setError('Please select a computer.');
      return;
    }
    if (!description.trim()) {
      setError('Description cannot be empty.');
      return;
    }
    if (file && file.size > 5 * 1024 * 1024) {
      setError('Image attachment must be 5 MB or smaller.');
      return;
    }

    const fd = new FormData();
    fd.append('computer_id', computerId);
    fd.append('category', category);
    fd.append('severity', severity);
    fd.append('title', title);
    fd.append('description', description.trim());
    if (file) fd.append('image', file);

    setSubmitting(true);
    try {
      const created = await api.postForm<{ reference_code: string }>('/complaints', fd);
      toast.success(`Complaint ${created.reference_code} submitted successfully.`);
      navigate('/student/complaints');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to submit complaint.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <PageHeader
        title="Report a Fault"
        subtitle="Select a workstation manually or scan its monitor bezel QR code for instant reporting."
      />

      <Card className="p-6">
        <form onSubmit={handleSubmit} className="space-y-4">
          {error && <ErrorBanner message={error} />}

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <SelectField label="Laboratory Filter" value={labId} onChange={(e) => setLabId(e.target.value)}>
              <option value="">All Laboratories</option>
              {labs.map((l) => (
                <option key={l.id} value={l.id}>
                  {l.lab_code} — {l.name}
                </option>
              ))}
            </SelectField>
            <SelectField
              label="Computer"
              required
              value={computerId}
              onChange={(e) => setComputerId(e.target.value)}
            >
              {computers.length === 0 && <option value="">No computers found</option>}
              {computers.map((pc) => (
                <option key={pc.id} value={pc.id}>
                  {pc.computer_code} ({humanizeEnum(pc.status)})
                </option>
              ))}
            </SelectField>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <SelectField
              label="Fault Category"
              value={category}
              onChange={(e) => setCategory(e.target.value)}
            >
              {FAULT_CATEGORIES.map((c) => (
                <option key={c} value={c}>
                  {humanizeEnum(c)}
                </option>
              ))}
            </SelectField>
            <SelectField
              label="Severity"
              value={severity}
              onChange={(e) => setSeverity(e.target.value)}
            >
              {SEVERITIES.map((s) => (
                <option key={s} value={s}>
                  {humanizeEnum(s)}
                </option>
              ))}
            </SelectField>
          </div>

          <InputField
            label="Issue Title"
            placeholder="Brief headline (e.g., No network access on Ethernet port)"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
          />

          <TextareaField
            label="Detailed Description"
            required
            placeholder="Include symptoms, error codes, and steps to reproduce..."
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />

          <div>
            <label className="lp-label">Evidence Photo (JPG, PNG, WEBP — max 5 MB)</label>
            <label className="flex cursor-pointer items-center justify-center gap-2 rounded-lg border border-dashed border-line bg-canvas/50 px-4 py-4 text-xs font-medium text-ink-secondary transition-colors hover:border-emerald-primary dark:border-line-dark dark:bg-surface-elevated">
              <Upload className="h-4 w-4" />
              {file ? `${file.name} (${(file.size / 1024).toFixed(0)} KB)` : 'Click to attach photo evidence'}
              <input
                type="file"
                accept=".jpg,.jpeg,.png,.webp"
                className="sr-only"
                onChange={(e) => setFile(e.target.files?.[0] || null)}
              />
            </label>
          </div>

          <div className="flex items-start gap-2 rounded-lg border border-emerald-200 bg-emerald-soft/40 p-3 text-xs text-emerald-900 dark:border-emerald-800 dark:bg-emerald-950/30 dark:text-emerald-200">
            <QrCode className="mt-0.5 h-4 w-4 shrink-0" />
            <span>
              Tip: Duplicate active complaints for the same computer and category are automatically
              blocked so technicians stay focused on a single tracked ticket.
            </span>
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => navigate(-1)}>
              Cancel
            </Button>
            <Button type="submit" loading={submitting}>
              Submit Complaint
            </Button>
          </div>
        </form>
      </Card>
    </div>
  );
};
