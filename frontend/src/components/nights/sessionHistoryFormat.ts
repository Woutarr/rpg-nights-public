import { formatDate, formatTime } from '@/lib/utils';

/**
 * Compact history panel datetime: "Sat 04/01/2020 · 19:00–23:00" in org timezone.
 */
export function formatSessionOccurrenceWindow(
  startsAt: string,
  endsAt: string | null | undefined,
  timeZone?: string,
  locale?: string
): string {
  const weekday = new Intl.DateTimeFormat(locale === 'nl' ? 'nl-NL' : 'en-GB', {
    weekday: 'short',
    timeZone: timeZone || undefined,
  }).format(new Date(startsAt));
  const start = `${weekday} ${formatDate(startsAt, timeZone)} · ${formatTime(startsAt, timeZone)}`;
  return endsAt ? `${start}–${formatTime(endsAt, timeZone)}` : start;
}
