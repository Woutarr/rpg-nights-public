import type { MessageRun } from '@/lib/api/endpoints/messaging';

export type BadgeVariant = 'success' | 'danger' | 'warning' | 'outline' | 'info';

export const LOG_CHANNELS = ['WHATSAPP', 'DISCORD', 'TELEGRAM'] as const;
export const LOG_OUTCOMES = [
  'SENT',
  'FAILED',
  'RETRYING',
  'PREPARED',
  'SKIPPED_CHANNEL',
  'SKIPPED_EMPTY',
] as const;
export const LOG_MESSAGE_TYPES = [
  'OPEN_SEAT_DIGEST',
  'NEW_TABLES',
  'CANCELLATIONS',
  'AVAILABLE_SESSIONS',
  'DAY_BEFORE_REMINDER',
] as const;

export function outcomeVariant(outcome: string): BadgeVariant {
  if (outcome === 'SENT') return 'success';
  if (outcome === 'FAILED') return 'danger';
  if (outcome === 'RETRYING') return 'warning';
  if (outcome === 'PREPARED') return 'info';
  return 'outline';
}

/** Date and time in the organisation's timezone, e.g. "17 Dec 2026, 16:26". */
export function formatRunTime(iso: string, timeZone: string, locale: string): string {
  return new Intl.DateTimeFormat(locale === 'nl' ? 'nl-NL' : 'en-GB', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    timeZone: timeZone || undefined,
  }).format(new Date(iso));
}

export function runChannel(run: MessageRun): string {
  return run.channel ?? 'INTERNAL';
}
