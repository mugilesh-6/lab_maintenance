export function formatDate(value?: string | null): string {
  if (!value) return '—';
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleDateString('en-US', { year: 'numeric', month: 'short', day: 'numeric' });
}

export function formatDateTime(value?: string | null): string {
  if (!value) return '—';
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleString('en-US', {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export function humanizeEnum(value?: string | null): string {
  if (!value) return '—';
  return value
    .toLowerCase()
    .split('_')
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(' ');
}

export const FAULT_CATEGORIES = [
  'KEYBOARD',
  'MOUSE',
  'MONITOR',
  'CPU',
  'NETWORK',
  'SOFTWARE',
  'OPERATING_SYSTEM',
  'OTHER',
] as const;

export const SEVERITIES = ['LOW', 'MEDIUM', 'HIGH', 'CRITICAL'] as const;

export const COMPUTER_STATUSES = [
  'AVAILABLE',
  'OCCUPIED',
  'FAULTY',
  'UNDER_MAINTENANCE',
  'OFFLINE',
] as const;
