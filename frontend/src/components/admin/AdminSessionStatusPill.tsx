'use client';

import { useEffect, useRef, useState } from 'react';
import { useTranslations } from 'next-intl';
import { Badge } from '@/components/ui';
import { allowedStatusTransitions, statusBadgeVariant } from '@/lib/adminSessionStatus';
import { cn } from '@/lib/utils';

interface AdminSessionStatusPillProps {
  status: string;
  statusBeforeCancel?: string | null;
  canRestore?: boolean;
  disabled?: boolean;
  onSelectTarget: (targetStatus: string) => void;
}

export function AdminSessionStatusPill({
  status,
  statusBeforeCancel,
  canRestore,
  disabled,
  onSelectTarget,
}: AdminSessionStatusPillProps) {
  const t = useTranslations('SuperAdmin.sessions');
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);

  const options = allowedStatusTransitions(status, statusBeforeCancel, canRestore);

  useEffect(() => {
    if (!open) return;
    const onDocClick = (e: MouseEvent) => {
      if (!rootRef.current?.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener('mousedown', onDocClick);
    return () => document.removeEventListener('mousedown', onDocClick);
  }, [open]);

  const label = t(`statuses.${status}` as 'statuses.DRAFT');

  return (
    <div className="relative inline-flex" ref={rootRef}>
      <button
        type="button"
        disabled={disabled || options.length === 0}
        className={cn(
          'rounded-full focus:outline-none focus-visible:ring-2 focus-visible:ring-ludis-primary',
          options.length === 0 && 'cursor-default'
        )}
        aria-haspopup={options.length > 0 ? 'listbox' : undefined}
        aria-expanded={open}
        onClick={() => options.length > 0 && setOpen((v) => !v)}
      >
        <Badge variant={statusBadgeVariant(status)} size="sm" className="cursor-pointer">
          {label}
          {options.length > 0 ? ' ▾' : ''}
        </Badge>
      </button>
      {open && options.length > 0 && (
        <ul
          role="listbox"
          className="absolute left-0 top-full z-20 mt-1 min-w-[12rem] rounded-lg border border-slate-200 dark:border-slate-600 bg-white dark:bg-slate-800 py-1 shadow-lg"
        >
          {options.map((opt) => (
            <li key={opt} role="option">
              <button
                type="button"
                className="w-full px-3 py-2 text-left text-sm hover:bg-slate-100 dark:hover:bg-slate-700"
                onClick={() => {
                  setOpen(false);
                  onSelectTarget(opt);
                }}
              >
                {t(`statuses.${opt}` as 'statuses.DRAFT')}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}