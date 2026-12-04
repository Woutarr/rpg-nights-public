'use client';

import { ReactNode } from 'react';
import { cn } from '@/lib/utils';

export type FilterFieldSize = 'search' | 'select' | 'date' | 'short';

const SIZE_CLASSES: Record<FilterFieldSize, string> = {
  search: 'w-full min-w-[10rem] sm:flex-1 sm:max-w-xs',
  select: 'w-full min-w-[10rem] sm:w-48 sm:shrink-0',
  date: 'w-full min-w-[10rem] sm:w-40 sm:shrink-0',
  short: 'w-full min-w-[10rem] sm:w-44 sm:shrink-0',
};

export interface FilterBarProps {
  children: ReactNode;
  className?: string;
}

export function FilterBar({ children, className }: FilterBarProps) {
  return (
    <div className={cn('flex flex-wrap items-end gap-3', className)}>{children}</div>
  );
}

export interface FilterFieldProps {
  children: ReactNode;
  size?: FilterFieldSize;
  className?: string;
}

export function FilterField({ children, size = 'select', className }: FilterFieldProps) {
  return <div className={cn(SIZE_CLASSES[size], className)}>{children}</div>;
}

/** Actions (e.g. CSV) aligned with labeled filter controls in a FilterBar. */
export interface FilterBarActionsProps {
  children: ReactNode;
  className?: string;
}

export function FilterBarActions({ children, className }: FilterBarActionsProps) {
  return (
    <div
      className={cn(
        'w-full sm:w-auto sm:shrink-0 sm:ml-auto flex flex-col',
        className
      )}
    >
      <span
        className="mb-1 block text-sm font-medium leading-5 text-transparent select-none"
        aria-hidden="true"
      >
        &nbsp;
      </span>
      <div className="flex flex-col gap-2 sm:items-end">{children}</div>
    </div>
  );
}