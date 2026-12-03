'use client';

import { ReactNode } from 'react';
import { Button, Select } from '@/components/ui';
import { cn } from '@/lib/utils';

export type DataGridColumn<T> = {
  id: string;
  header: string;
  sortable?: boolean;
  sortKey?: string;
  className?: string;
  hideOnMobile?: boolean;
  /** Hidden between md and xl; shown in card list on mobile unless hideOnMobile */
  hideUntilXl?: boolean;
  cell: (row: T) => ReactNode;
  mobileLabel?: string;
};

interface DataGridProps<T> {
  rows: T[];
  columns: DataGridColumn<T>[];
  rowKey: (row: T) => string;
  sort?: string;
  onSortChange?: (sort: string) => void;
  total: number;
  skip: number;
  pageSize: number;
  onPageChange: (skip: number) => void;
  onPageSizeChange?: (size: number) => void;
  pageSizeOptions?: number[];
  onRowClick?: (row: T) => void;
  selectedKey?: string | null;
  emptyMessage?: string;
  previousLabel: string;
  nextLabel: string;
  pageSummary?: (from: number, to: number, total: number) => string;
}

function toggleSort(current: string | undefined, key: string): string {
  if (current === key) return `-${key}`;
  if (current === `-${key}`) return key;
  return `-${key}`;
}

export function DataGrid<T>({
  rows,
  columns,
  rowKey,
  sort,
  onSortChange,
  total,
  skip,
  pageSize,
  onPageChange,
  onPageSizeChange,
  pageSizeOptions = [25, 50, 100],
  onRowClick,
  selectedKey,
  emptyMessage,
  previousLabel,
  nextLabel,
  pageSummary,
}: DataGridProps<T>) {
  const from = total === 0 ? 0 : skip + 1;
  const to = Math.min(skip + rows.length, total);

  return (
    <div className="space-y-4">
      <div className="hidden md:block overflow-x-auto rounded-lg border border-slate-200 dark:border-slate-700 max-w-full">
        <table className="w-full max-w-full text-sm">
          <thead className="bg-slate-50 dark:bg-slate-800/80">
            <tr>
              {columns.map((col) => (
                <th
                  key={col.id}
                  className={cn(
                    'px-3 py-2 text-left font-medium text-slate-700 dark:text-slate-200',
                    col.hideUntilXl && 'hidden xl:table-cell',
                    col.className
                  )}
                >
                  {col.sortable && onSortChange && col.sortKey ? (
                    <button
                      type="button"
                      className="hover:underline"
                      onClick={() => onSortChange(toggleSort(sort, col.sortKey!))}
                    >
                      {col.header}
                      {sort === col.sortKey || sort === `-${col.sortKey}` ? (
                        <span className="ml-1">{sort.startsWith('-') ? '↓' : '↑'}</span>
                      ) : null}
                    </button>
                  ) : (
                    col.header
                  )}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.length === 0 ? (
              <tr>
                <td
                  colSpan={columns.length}
                  className="px-3 py-8 text-center text-slate-500"
                >
                  {emptyMessage}
                </td>
              </tr>
            ) : (
              rows.map((row) => {
                const key = rowKey(row);
                const isSelected = selectedKey != null && selectedKey === key;
                return (
                <tr
                  key={key}
                  className={cn(
                    'border-t border-slate-100 dark:border-slate-800',
                    onRowClick && 'cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-800/40',
                    isSelected && 'bg-ludis-primary/10 hover:bg-ludis-primary/15'
                  )}
                  aria-selected={isSelected}
                  onClick={() => onRowClick?.(row)}
                >
                  {columns.map((col) => (
                    <td
                      key={col.id}
                      className={cn(
                        'px-3 py-2',
                        col.hideUntilXl && 'hidden xl:table-cell',
                        col.className
                      )}
                    >
                      {col.cell(row)}
                    </td>
                  ))}
                </tr>
              );
              })
            )}
          </tbody>
        </table>
      </div>

      <ul className="md:hidden space-y-3">
        {rows.length === 0 ? (
          <li className="text-center text-slate-500 py-6">{emptyMessage}</li>
        ) : (
          rows.map((row) => {
            const key = rowKey(row);
            const isSelected = selectedKey != null && selectedKey === key;
            return (
            <li
              key={key}
              className={cn(
                'rounded-lg border border-slate-200 dark:border-slate-700 p-3 space-y-1',
                onRowClick && 'cursor-pointer active:bg-slate-50 dark:active:bg-slate-800',
                isSelected && 'border-ludis-primary bg-ludis-primary/10'
              )}
              aria-selected={isSelected}
              onClick={() => onRowClick?.(row)}
            >
              {columns
                .filter((c) => !c.hideOnMobile)
                .map((col) => (
                  <div key={col.id} className="flex justify-between gap-2 text-sm">
                    <span className="text-slate-500">{col.mobileLabel ?? col.header}</span>
                    <span className="text-right">{col.cell(row)}</span>
                  </div>
                ))}
            </li>
          );
          })
        )}
      </ul>

      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <p className="text-sm text-slate-600 dark:text-slate-400">
          {pageSummary ? pageSummary(from, to, total) : `${from}–${to} / ${total}`}
        </p>
        <div className="flex items-center gap-2">
          {onPageSizeChange && (
            <Select
              value={String(pageSize)}
              onChange={(e) => onPageSizeChange(Number(e.target.value))}
              options={pageSizeOptions.map((n) => ({ value: String(n), label: String(n) }))}
              aria-label="Page size"
            />
          )}
          <Button
            variant="ghost"
            size="sm"
            disabled={skip <= 0}
            onClick={() => onPageChange(Math.max(0, skip - pageSize))}
          >
            {previousLabel}
          </Button>
          <Button
            variant="ghost"
            size="sm"
            disabled={skip + pageSize >= total}
            onClick={() => onPageChange(skip + pageSize)}
          >
            {nextLabel}
          </Button>
        </div>
      </div>
    </div>
  );
}