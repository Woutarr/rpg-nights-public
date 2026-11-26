import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';

/**
 * Merge Tailwind CSS classes with clsx.
 */
export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs));
}

/**
 * Format a date for display.
 */
export function formatDate(
  date: string | Date,
  locale: string = 'nl',
  timeZone?: string
): string {
  const d = typeof date === 'string' ? new Date(date) : date;
  const tag = locale === 'nl' ? 'nl-NL' : 'en-US';
  return d.toLocaleDateString(tag, {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
    ...(timeZone ? { timeZone } : {}),
  });
}

/**
 * Format a time for display.
 */
export function formatTime(
  date: string | Date,
  locale: string = 'nl',
  timeZone?: string
): string {
  const d = typeof date === 'string' ? new Date(date) : date;
  const tag = locale === 'nl' ? 'nl-NL' : 'en-US';
  return d.toLocaleTimeString(tag, {
    hour: '2-digit',
    minute: '2-digit',
    ...(timeZone ? { timeZone } : {}),
  });
}

/**
 * Format relative time (e.g., "5 minutes ago").
 */
export function formatRelativeTime(
  date: string | Date,
  locale: string = 'nl'
): string {
  const d = typeof date === 'string' ? new Date(date) : date;
  const now = new Date();
  const diffMs = now.getTime() - d.getTime();
  const diffMins = Math.floor(diffMs / 60000);
  const diffHours = Math.floor(diffMins / 60);
  const diffDays = Math.floor(diffHours / 24);

  const rtf = new Intl.RelativeTimeFormat(locale, { numeric: 'auto' });

  if (diffMins < 1) return locale === 'nl' ? 'Zojuist' : 'Just now';
  if (diffMins < 60) return rtf.format(-diffMins, 'minute');
  if (diffHours < 24) return rtf.format(-diffHours, 'hour');
  if (diffDays < 7) return rtf.format(-diffDays, 'day');

  return formatDate(d, locale);
}