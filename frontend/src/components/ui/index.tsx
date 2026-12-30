import React, { useEffect } from 'react';
import { AlertTriangle, Inbox, X } from 'lucide-react';
import { humanizeEnum } from '@/utils/format';

export const BrandLogo: React.FC<{ light?: boolean; compact?: boolean }> = ({
  light = false,
  compact = false,
}) => (
  <div className="flex items-center gap-2.5">
    <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-gold/40 bg-emerald-primary text-gold shadow-sm">
      <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2">
        <rect x="3" y="4" width="18" height="12" rx="2" />
        <path d="M8 20h8M12 16v4" strokeLinecap="round" />
        <path d="M6.5 10h2.5l1.5-2.5 2 5 1.5-2.5h3" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    </div>
    {!compact && (
      <div className="leading-tight">
        <div className={`text-base font-bold tracking-tight ${light ? 'text-white' : 'text-ink dark:text-ink-dark'}`}>
          Lab<span className="text-gold">Pulse</span>
        </div>
        <div className={`text-[10px] font-medium uppercase tracking-[0.14em] ${light ? 'text-white/65' : 'text-ink-secondary dark:text-ink-dark-secondary'}`}>
          Campus Systems
        </div>
      </div>
    )}
  </div>
);

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'gold' | 'danger' | 'ghost';
  size?: 'sm' | 'md';
  loading?: boolean;
}

export const Button: React.FC<ButtonProps> = ({
  variant = 'primary',
  size = 'md',
  loading = false,
  disabled,
  className = '',
  children,
  ...props
}) => {
  const variantCls = {
    primary: 'lp-btn-primary',
    secondary: 'lp-btn-secondary',
    gold: 'lp-btn-gold',
    danger: 'lp-btn-danger',
    ghost:
      'inline-flex items-center justify-center gap-2 rounded-lg px-3 py-2 text-sm font-medium text-ink-secondary transition-colors hover:bg-canvas hover:text-ink dark:text-ink-dark-secondary dark:hover:bg-line-dark dark:hover:text-white',
  }[variant];
  const sizeCls = size === 'sm' ? '!px-3 !py-1.5 !text-xs' : '';
  return (
    <button
      disabled={disabled || loading}
      className={`${variantCls} ${sizeCls} ${className}`}
      {...props}
    >
      {loading && (
        <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-current border-t-transparent" />
      )}
      {children}
    </button>
  );
};

export const Card: React.FC<{
  children: React.ReactNode;
  className?: string;
}> = ({ children, className = '' }) => (
  <div className={`lp-card ${className}`}>{children}</div>
);

export const StatCard: React.FC<{
  label: string;
  value: string | number;
  hint?: string;
  icon: React.ReactNode;
  tone?: 'emerald' | 'gold' | 'red' | 'amber' | 'blue' | 'slate';
}> = ({ label, value, hint, icon, tone = 'emerald' }) => {
  const iconCls = {
    emerald: 'bg-emerald-soft text-emerald-primary dark:bg-emerald-primary/20 dark:text-emerald-300',
    gold: 'bg-gold-soft text-gold-dark dark:bg-gold/15 dark:text-gold',
    red: 'bg-rose-50 text-rose-600 dark:bg-rose-950/40 dark:text-rose-300',
    amber: 'bg-amber-50 text-amber-600 dark:bg-amber-950/40 dark:text-amber-300',
    blue: 'bg-sky-50 text-sky-600 dark:bg-sky-950/40 dark:text-sky-300',
    slate: 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300',
  }[tone];

  return (
    <Card className="p-5 transition-shadow hover:shadow-card-hover">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-ink-secondary dark:text-ink-dark-secondary">
            {label}
          </p>
          <p className="mt-2 text-2xl font-bold tracking-tight text-ink dark:text-ink-dark">
            {value}
          </p>
          {hint && (
            <p className="mt-1 text-xs text-ink-secondary dark:text-ink-dark-secondary">{hint}</p>
          )}
        </div>
        <div className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${iconCls}`}>
          {icon}
        </div>
      </div>
    </Card>
  );
};

export const StatusBadge: React.FC<{ status: string; className?: string }> = ({
  status,
  className = '',
}) => {
  const s = status.toUpperCase();
  let cls = 'bg-slate-100 text-slate-700 border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700';

  if (['AVAILABLE', 'ACTIVE', 'RESOLVED', 'CLOSED', 'COMPLETED', 'PUBLISHED', 'EXCELLENT', 'GOOD'].includes(s)) {
    cls = 'bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800';
  } else if (['OCCUPIED', 'CONFIRMED', 'ASSIGNED', 'ACCEPTED', 'GENERAL', 'LOW'].includes(s)) {
    cls = 'bg-sky-50 text-sky-800 border-sky-200 dark:bg-sky-950/50 dark:text-sky-300 dark:border-sky-800';
  } else if (['UNDER_MAINTENANCE', 'MAINTENANCE', 'IN_PROGRESS', 'WAITING_FOR_PARTS', 'SCHEDULED', 'MEDIUM', 'NEEDS_ATTENTION', 'PENDING'].includes(s)) {
    cls = 'bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/50 dark:text-amber-300 dark:border-amber-800';
  } else if (['FAULTY', 'CRITICAL', 'HIGH', 'REOPENED', 'REJECTED', 'URGENT', 'LAB_CLOSURE', 'OVERDUE'].includes(s)) {
    cls = 'bg-rose-50 text-rose-800 border-rose-200 dark:bg-rose-950/50 dark:text-rose-300 dark:border-rose-800';
  } else if (['VERIFIED', 'REPORTED'].includes(s)) {
    cls = 'bg-gold-soft text-gold-dark border-gold/40 dark:bg-gold/15 dark:text-gold dark:border-gold/30';
  }

  return (
    <span
      className={`inline-flex items-center whitespace-nowrap rounded-full border px-2.5 py-0.5 text-[11px] font-semibold tracking-wide ${cls} ${className}`}
    >
      {humanizeEnum(s)}
    </span>
  );
};

export const PageHeader: React.FC<{
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
}> = ({ title, subtitle, actions }) => (
  <div className="mb-6 flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
    <div>
      <h1 className="text-2xl font-bold tracking-tight text-ink dark:text-ink-dark">{title}</h1>
      {subtitle && (
        <p className="mt-1 text-sm text-ink-secondary dark:text-ink-dark-secondary">{subtitle}</p>
      )}
    </div>
    {actions && <div className="flex flex-wrap items-center gap-2.5">{actions}</div>}
  </div>
);

export const Modal: React.FC<{
  open: boolean;
  onClose: () => void;
  title: string;
  subtitle?: string;
  size?: 'md' | 'lg' | 'xl';
  children: React.ReactNode;
}> = ({ open, onClose, title, subtitle, size = 'md', children }) => {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    if (open) window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;
  const maxW = { md: 'max-w-lg', lg: 'max-w-2xl', xl: 'max-w-4xl' }[size];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-emerald-deep/45 p-4 backdrop-blur-[2px]">
      <div
        role="dialog"
        aria-modal="true"
        aria-label={title}
        className={`flex max-h-[90vh] w-full flex-col overflow-hidden rounded-2xl border border-line bg-surface shadow-modal dark:border-line-dark dark:bg-surface-dark ${maxW}`}
      >
        <div className="flex items-start justify-between border-b border-line px-6 py-4 dark:border-line-dark">
          <div>
            <h2 className="text-lg font-bold text-ink dark:text-ink-dark">{title}</h2>
            {subtitle && (
              <p className="mt-0.5 text-xs text-ink-secondary dark:text-ink-dark-secondary">{subtitle}</p>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-ink-secondary hover:bg-canvas hover:text-ink dark:hover:bg-line-dark dark:hover:text-white"
            aria-label="Close modal"
          >
            <X className="h-5 w-5" />
          </button>
        </div>
        <div className="overflow-y-auto px-6 py-5">{children}</div>
      </div>
    </div>
  );
};

export const ConfirmDialog: React.FC<{
  open: boolean;
  title: string;
  message: string;
  confirmLabel?: string;
  danger?: boolean;
  loading?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}> = ({
  open,
  title,
  message,
  confirmLabel = 'Confirm',
  danger = false,
  loading = false,
  onConfirm,
  onCancel,
}) => (
  <Modal open={open} onClose={onCancel} title={title} size="md">
    <div className="flex items-start gap-3">
      <div
        className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${
          danger ? 'bg-rose-50 text-rose-600' : 'bg-gold-soft text-gold-dark'
        }`}
      >
        <AlertTriangle className="h-5 w-5" />
      </div>
      <p className="text-sm leading-relaxed text-ink-secondary dark:text-ink-dark-secondary">{message}</p>
    </div>
    <div className="mt-6 flex justify-end gap-2.5">
      <Button variant="secondary" onClick={onCancel} disabled={loading}>
        Cancel
      </Button>
      <Button variant={danger ? 'danger' : 'primary'} onClick={onConfirm} loading={loading}>
        {confirmLabel}
      </Button>
    </div>
  </Modal>
);

export const LoadingSkeleton: React.FC<{ rows?: number; className?: string }> = ({
  rows = 4,
  className = '',
}) => (
  <div className={`space-y-3 ${className}`} aria-busy="true">
    {Array.from({ length: rows }).map((_, i) => (
      <div
        key={i}
        className="h-12 w-full animate-pulse rounded-xl bg-line/70 dark:bg-line-dark/70"
      />
    ))}
  </div>
);

export const EmptyState: React.FC<{
  title: string;
  description: string;
  action?: React.ReactNode;
}> = ({ title, description, action }) => (
  <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-line bg-canvas/50 px-6 py-12 text-center dark:border-line-dark dark:bg-surface-elevated/40">
    <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-emerald-soft text-emerald-primary dark:bg-emerald-primary/20 dark:text-gold">
      <Inbox className="h-6 w-6" />
    </div>
    <h3 className="text-base font-semibold text-ink dark:text-ink-dark">{title}</h3>
    <p className="mt-1 max-w-sm text-sm text-ink-secondary dark:text-ink-dark-secondary">{description}</p>
    {action && <div className="mt-4">{action}</div>}
  </div>
);

export const ErrorBanner: React.FC<{ message: string; onRetry?: () => void }> = ({
  message,
  onRetry,
}) => (
  <div className="flex items-center justify-between gap-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800 dark:border-rose-800 dark:bg-rose-950/40 dark:text-rose-200">
    <div className="flex items-center gap-2.5">
      <AlertTriangle className="h-4 w-4 shrink-0" />
      <span>{message}</span>
    </div>
    {onRetry && (
      <Button size="sm" variant="secondary" onClick={onRetry}>
        Retry
      </Button>
    )}
  </div>
);

export const InputField: React.FC<
  React.InputHTMLAttributes<HTMLInputElement> & { label: string; error?: string }
> = ({ label, error, className = '', id, ...props }) => {
  const inputId = id || label.toLowerCase().replace(/\s+/g, '-');
  return (
    <div>
      <label htmlFor={inputId} className="lp-label">
        {label}
      </label>
      <input id={inputId} className={`lp-input ${error ? '!border-rose-400' : ''} ${className}`} {...props} />
      {error && <p className="mt-1 text-xs font-medium text-rose-600">{error}</p>}
    </div>
  );
};

export const SelectField: React.FC<
  React.SelectHTMLAttributes<HTMLSelectElement> & { label: string; error?: string }
> = ({ label, error, className = '', id, children, ...props }) => {
  const selectId = id || label.toLowerCase().replace(/\s+/g, '-');
  return (
    <div>
      <label htmlFor={selectId} className="lp-label">
        {label}
      </label>
      <select id={selectId} className={`lp-input ${error ? '!border-rose-400' : ''} ${className}`} {...props}>
        {children}
      </select>
      {error && <p className="mt-1 text-xs font-medium text-rose-600">{error}</p>}
    </div>
  );
};

export const TextareaField: React.FC<
  React.TextareaHTMLAttributes<HTMLTextAreaElement> & { label: string; error?: string }
> = ({ label, error, className = '', id, ...props }) => {
  const fieldId = id || label.toLowerCase().replace(/\s+/g, '-');
  return (
    <div>
      <label htmlFor={fieldId} className="lp-label">
        {label}
      </label>
      <textarea
        id={fieldId}
        className={`lp-input min-h-[92px] ${error ? '!border-rose-400' : ''} ${className}`}
        {...props}
      />
      {error && <p className="mt-1 text-xs font-medium text-rose-600">{error}</p>}
    </div>
  );
};
