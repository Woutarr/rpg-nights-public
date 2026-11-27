'use client';

import { useEffect, useId, useRef, useState } from 'react';
import { cn } from '@/lib/utils';

export interface MultiSelectOption {
  value: string;
  label: string;
  disabled?: boolean;
}

export interface MultiSelectProps {
  label?: string;
  options: MultiSelectOption[];
  value: string[];
  onChange: (values: string[]) => void;
  placeholder?: string;
  disabled?: boolean;
  className?: string;
}

export function MultiSelect({
  label,
  options,
  value,
  onChange,
  placeholder = 'Select…',
  disabled = false,
  className,
}: MultiSelectProps) {
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const listId = useId();

  useEffect(() => {
    const onDocClick = (e: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    if (open) document.addEventListener('mousedown', onDocClick);
    return () => document.removeEventListener('mousedown', onDocClick);
  }, [open]);

  const toggle = (optionValue: string) => {
    if (value.includes(optionValue)) {
      onChange(value.filter((v) => v !== optionValue));
    } else {
      onChange([...value, optionValue]);
    }
  };

  const selectAll = () => onChange(options.filter((o) => !o.disabled).map((o) => o.value));
  const clearAll = () => onChange([]);

  const selectedLabels = value
    .map((v) => options.find((o) => o.value === v)?.label)
    .filter(Boolean) as string[];

  return (
    <div className={cn('w-full relative', className)} ref={rootRef}>
      {label && (
        <span className="block text-sm font-medium text-slate-600 dark:text-slate-300 mb-1">
          {label}
        </span>
      )}
      <button
        type="button"
        disabled={disabled}
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        aria-haspopup="listbox"
        aria-controls={listId}
        className={cn(
          'w-full min-h-[44px] px-3 py-2 rounded-lg border text-left flex flex-wrap gap-1 items-center',
          'bg-white dark:bg-ludis-card border-slate-300 dark:border-slate-600',
          'text-slate-900 dark:text-white',
          disabled && 'opacity-50 cursor-not-allowed'
        )}
      >
        {selectedLabels.length === 0 ? (
          <span className="text-slate-500">{placeholder}</span>
        ) : (
          selectedLabels.map((lbl) => (
            <span
              key={lbl}
              className="text-xs px-2 py-0.5 rounded-full bg-slate-100 dark:bg-slate-700"
            >
              {lbl}
            </span>
          ))
        )}
      </button>
      {open && (
        <div
          id={listId}
          role="listbox"
          aria-multiselectable
          className="absolute z-50 mt-1 w-full max-h-64 overflow-auto rounded-lg border shadow-lg bg-white dark:bg-slate-800 border-slate-200 dark:border-slate-600 p-2"
        >
          <div className="flex gap-2 mb-2 pb-2 border-b border-slate-200 dark:border-slate-700">
            <button
              type="button"
              className="text-xs text-ludis-primary hover:underline"
              onClick={selectAll}
            >
              Select all
            </button>
            <button
              type="button"
              className="text-xs text-slate-600 dark:text-slate-400 hover:underline"
              onClick={clearAll}
            >
              Clear
            </button>
          </div>
          {options.map((opt) => (
            <label
              key={opt.value}
              className="flex items-center gap-2 px-2 py-1.5 rounded hover:bg-slate-50 dark:hover:bg-slate-700/50 cursor-pointer"
            >
              <input
                type="checkbox"
                checked={value.includes(opt.value)}
                disabled={opt.disabled || disabled}
                onChange={() => toggle(opt.value)}
              />
              <span className="text-sm text-slate-900 dark:text-white">{opt.label}</span>
            </label>
          ))}
        </div>
      )}
    </div>
  );
}
