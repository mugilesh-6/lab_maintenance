import React from 'react';
import { Monitor } from 'lucide-react';
import type { Computer, ComputerStatus } from '@/types';
import { humanizeEnum } from '@/utils/format';

const STATUS_STYLE: Record<ComputerStatus, { tile: string; dot: string; label: string }> = {
  AVAILABLE: {
    tile: 'border-emerald-300 bg-emerald-50/80 hover:border-emerald-500 text-emerald-900 dark:border-emerald-700/70 dark:bg-emerald-950/35 dark:text-emerald-200',
    dot: 'bg-emerald-500',
    label: 'Available',
  },
  OCCUPIED: {
    tile: 'border-sky-300 bg-sky-50/80 hover:border-sky-500 text-sky-900 dark:border-sky-700/70 dark:bg-sky-950/35 dark:text-sky-200',
    dot: 'bg-sky-500',
    label: 'Occupied',
  },
  FAULTY: {
    tile: 'border-rose-300 bg-rose-50/85 hover:border-rose-500 text-rose-900 dark:border-rose-700/70 dark:bg-rose-950/35 dark:text-rose-200',
    dot: 'bg-rose-500',
    label: 'Faulty',
  },
  UNDER_MAINTENANCE: {
    tile: 'border-amber-300 bg-amber-50/85 hover:border-amber-500 text-amber-900 dark:border-amber-700/70 dark:bg-amber-950/35 dark:text-amber-200',
    dot: 'bg-amber-500',
    label: 'Maintenance',
  },
  OFFLINE: {
    tile: 'border-slate-300 bg-slate-100/80 hover:border-slate-400 text-slate-700 dark:border-slate-700 dark:bg-slate-800/50 dark:text-slate-300',
    dot: 'bg-slate-400',
    label: 'Offline',
  },
};

export const ComputerStatusLegend: React.FC = () => (
  <div className="flex flex-wrap items-center gap-3 text-xs font-medium text-ink-secondary dark:text-ink-dark-secondary">
    {(Object.keys(STATUS_STYLE) as ComputerStatus[]).map((key) => (
      <span key={key} className="inline-flex items-center gap-1.5">
        <span className={`h-2.5 w-2.5 rounded-full ${STATUS_STYLE[key].dot}`} />
        {STATUS_STYLE[key].label}
      </span>
    ))}
  </div>
);

export const ComputerGrid: React.FC<{
  computers: Computer[];
  onSelect?: (computer: Computer) => void;
  selectedId?: number | null;
}> = ({ computers, onSelect, selectedId }) => (
  <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6">
    {computers.map((pc) => {
      const st = STATUS_STYLE[pc.status] || STATUS_STYLE.OFFLINE;
      const isSelected = selectedId === pc.id;
      return (
        <button
          key={pc.id}
          type="button"
          onClick={() => onSelect?.(pc)}
          className={`group flex flex-col items-start rounded-xl border p-3 text-left transition-all hover:shadow-card-hover ${st.tile} ${
            isSelected ? 'ring-2 ring-gold ring-offset-2 dark:ring-offset-canvas-dark' : ''
          }`}
        >
          <div className="flex w-full items-center justify-between gap-1">
            <Monitor className="h-4 w-4 opacity-85" />
            <span className={`h-2.5 w-2.5 rounded-full ${st.dot}`} />
          </div>
          <span className="mt-2 font-mono text-xs font-semibold tracking-tight">
            {pc.computer_code}
          </span>
          <span className="mt-0.5 text-[11px] opacity-80">{humanizeEnum(pc.status)}</span>
          {pc.active_complaints > 0 && (
            <span className="mt-1.5 rounded bg-white/75 px-1.5 py-0.5 text-[10px] font-semibold text-rose-700 dark:bg-black/30 dark:text-rose-200">
              {pc.active_complaints} active fault{pc.active_complaints > 1 ? 's' : ''}
            </span>
          )}
        </button>
      );
    })}
  </div>
);
