import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { AlertTriangle, CheckCircle2, Monitor, QrCode, Upload } from 'lucide-react';
import {
  BrandLogo,
  Button,
  Card,
  ErrorBanner,
  InputField,
  LoadingSkeleton,
  SelectField,
  StatusBadge,
  TextareaField,
} from '@/components/ui';
import { useAuth } from '@/hooks/useAuth';
import { useToast } from '@/hooks/useToast';
import { api } from '@/services/api';
import { FAULT_CATEGORIES, SEVERITIES, humanizeEnum } from '@/utils/format';

interface QrLookup {
  computer_id: number;
  computer_code: string;
  computer_name: string;
  status: string;
  last_status_source: string;
  laboratory_id: number;
  laboratory_name: string;
  laboratory_code: string;
  building: string;
  floor: string;
  active_complaints: number;
}

export const QrScanPage: React.FC = () => {
  const { token } = useParams<{ token: string }>();
  const { isAuthenticated } = useAuth();
  const navigate = useNavigate();
  const toast = useToast();

  const [lookup, setLookup] = useState<QrLookup | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [submittedRef, setSubmittedRef] = useState('');

  const [category, setCategory] = useState('MONITOR');
  const [severity, setSeverity] = useState('MEDIUM');
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [file, setFile] = useState<File | null>(null);

  useEffect(() => {
    const load = async () => {
      if (!token) {
        setError('Missing QR code identifier.');
        setLoading(false);
        return;
      }
      try {
        const res = await api.get<QrLookup>(`/qr/lookup/${encodeURIComponent(token)}`);
        setLookup(res);
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Invalid QR code.');
      } finally {
        setLoading(false);
      }
    };
    void load();
  }, [token]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!lookup) return;
    setError('');
    if (!description.trim()) {
      setError('Please describe the problem you encountered.');
      return;
    }
    const fd = new FormData();
    fd.append('computer_id', String(lookup.computer_id));
    fd.append('category', category);
    fd.append('severity', severity);
    fd.append('title', title);
    fd.append('description', description.trim());
    fd.append('reported_via_qr', 'true');
    if (file) fd.append('image', file);

    setSubmitting(true);
    try {
      const created = await api.postForm<{ reference_code: string }>('/complaints', fd);
      setSubmittedRef(created.reference_code);
      toast.success(`Fault ticket ${created.reference_code} submitted.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not submit fault report.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-canvas px-4 py-10 dark:bg-canvas-dark">
      <div className="mx-auto max-w-xl">
        <div className="mb-6 flex items-center justify-between">
          <Link to="/">
            <BrandLogo />
          </Link>
          <span className="inline-flex items-center gap-1.5 rounded-full border border-gold/40 bg-gold-soft px-3 py-1 text-xs font-semibold text-gold-dark dark:bg-gold/15 dark:text-gold">
            <QrCode className="h-3.5 w-3.5" />
            Verified QR Endpoint
          </span>
        </div>

        <Card className="p-6 sm:p-8">
          {loading ? (
            <LoadingSkeleton rows={4} />
          ) : !lookup ? (
            <div className="text-center">
              <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-rose-50 text-rose-600">
                <AlertTriangle className="h-6 w-6" />
              </div>
              <h1 className="text-xl font-bold text-ink dark:text-ink-dark">Invalid QR Code</h1>
              <p className="mt-2 text-sm text-ink-secondary dark:text-ink-dark-secondary">
                {error || 'This QR code does not match any active workstation in LabPulse.'}
              </p>
              <Link to="/" className="lp-btn-primary mt-5 inline-flex">
                Return Home
              </Link>
            </div>
          ) : submittedRef ? (
            <div className="text-center">
              <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-emerald-50 text-emerald-primary">
                <CheckCircle2 className="h-6 w-6" />
              </div>
              <h1 className="text-xl font-bold">Complaint Logged</h1>
              <p className="mt-2 text-sm text-ink-secondary dark:text-ink-dark-secondary">
                Reference ID:{' '}
                <span className="font-mono font-bold text-emerald-primary dark:text-gold">
                  {submittedRef}
                </span>
              </p>
              <div className="mt-6 flex justify-center gap-3">
                <Button onClick={() => navigate('/student/complaints')}>Track Complaint</Button>
                <Button variant="secondary" onClick={() => navigate('/')}>
                  Home
                </Button>
              </div>
            </div>
          ) : (
            <>
              <div className="flex items-start justify-between gap-4 border-b border-line pb-4 dark:border-line-dark">
                <div>
                  <div className="flex items-center gap-2">
                    <Monitor className="h-5 w-5 text-emerald-primary dark:text-gold" />
                    <h1 className="font-mono text-xl font-bold">{lookup.computer_code}</h1>
                  </div>
                  <p className="mt-1 text-sm text-ink-secondary dark:text-ink-dark-secondary">
                    {lookup.laboratory_name} · {lookup.building}, {lookup.floor}
                  </p>
                </div>
                <StatusBadge status={lookup.status} />
              </div>

              <p className="mt-3 text-xs text-ink-secondary dark:text-ink-dark-secondary">
                Active complaints on this system: <strong>{lookup.active_complaints}</strong>. Read-only
                QR links prevent unauthorized hardware modifications.
              </p>

              {!isAuthenticated ? (
                <div className="mt-6 rounded-xl border border-line bg-canvas p-5 text-center dark:border-line-dark dark:bg-surface-elevated">
                  <h2 className="text-base font-bold">Sign in to report a fault</h2>
                  <p className="mt-1 text-xs text-ink-secondary dark:text-ink-dark-secondary">
                    Authentication is required to link your ticket and send real-time repair updates.
                  </p>
                  <Link
                    to={`/login?next=${encodeURIComponent(`/qr/${token}`)}`}
                    className="lp-btn-primary mt-4 inline-flex"
                  >
                    Sign In &amp; Continue
                  </Link>
                </div>
              ) : (
                <form onSubmit={handleSubmit} className="mt-6 space-y-4">
                  {error && <ErrorBanner message={error} />}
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
                    label="Short Summary (Optional)"
                    placeholder="e.g., Monitor HDMI cable flickering"
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                  />
                  <TextareaField
                    label="Problem Description"
                    required
                    placeholder="Describe what happened, any error messages, and whether it prevents lab work..."
                    value={description}
                    onChange={(e) => setDescription(e.target.value)}
                  />
                  <div>
                    <label className="lp-label">Photo Attachment (Optional, JPG/PNG/WEBP, max 5MB)</label>
                    <label className="flex cursor-pointer items-center justify-center gap-2 rounded-lg border border-dashed border-line bg-canvas/50 px-4 py-3 text-xs font-medium text-ink-secondary hover:border-emerald-primary dark:border-line-dark dark:bg-surface-elevated">
                      <Upload className="h-4 w-4" />
                      {file ? file.name : 'Choose an image file'}
                      <input
                        type="file"
                        accept=".jpg,.jpeg,.png,.webp"
                        className="sr-only"
                        onChange={(e) => setFile(e.target.files?.[0] || null)}
                      />
                    </label>
                  </div>
                  <Button type="submit" className="w-full" loading={submitting}>
                    Submit Fault Report
                  </Button>
                </form>
              )}
            </>
          )}
        </Card>
      </div>
    </div>
  );
};
