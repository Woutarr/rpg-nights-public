function localeTag(locale?: string): string | undefined {
  if (!locale) return undefined;
  return locale === 'nl' ? 'nl-NL' : locale === 'en' ? 'en-US' : locale;
}

/**
 * Compact history panel datetime: "Sat 1 Jan 2020 · 19:00–23:00" in org timezone.
 */
export function formatSessionOccurrenceWindow(
  startsAt: string,
  endsAt: string | null | undefined,
  timeZone?: string,
  locale?: string
): string {
  const tag = localeTag(locale);
  const start = new Date(startsAt);
  const datePart = new Intl.DateTimeFormat(tag, {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    timeZone: timeZone || undefined,
  }).format(start);

  const timeFmt = new Intl.DateTimeFormat(tag, {
    hour: '2-digit',
    minute: '2-digit',
    timeZone: timeZone || undefined,
  });
  const startTime = timeFmt.format(start);
  if (!endsAt) {
    return `${datePart} · ${startTime}`;
  }
  const endTime = timeFmt.format(new Date(endsAt));
  return `${datePart} · ${startTime}–${endTime}`;
}