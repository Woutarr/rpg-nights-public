import type { NightTableFormValues } from '@/components/nights/NightTableFormFields';

export type SeriesAgeBounds = {
  seriesMinAge?: number | null;
  seriesMaxAge?: number | null;
};

function stricterMin(current: number | '', floor: number): number {
  if (current === '') return floor;
  return Math.max(current, floor);
}

function stricterMax(current: number | '', ceiling: number): number {
  if (current === '') return ceiling;
  return Math.min(current, ceiling);
}

/** Apply series floor/ceiling onto form values (keep stricter session ages). */
export function mergeSeriesAgeBoundsIntoForm(
  form: NightTableFormValues,
  bounds: SeriesAgeBounds
): NightTableFormValues {
  const { seriesMinAge, seriesMaxAge } = bounds;
  const needsAge =
    seriesMinAge != null || seriesMaxAge != null;
  const next: NightTableFormValues = { ...form };
  if (needsAge) {
    next.useAgeLimit = true;
  }
  if (seriesMinAge != null) {
    next.minAge = stricterMin(next.minAge, seriesMinAge);
  }
  if (seriesMaxAge != null) {
    next.useMaxAge = true;
    next.maxAge = stricterMax(next.maxAge, seriesMaxAge);
  }
  return next;
}

export function clampAgeInput(
  value: number,
  field: 'min' | 'max',
  bounds: SeriesAgeBounds
): number {
  let v = value;
  if (field === 'min' && bounds.seriesMinAge != null) {
    v = Math.max(v, bounds.seriesMinAge);
  }
  if (field === 'max' && bounds.seriesMaxAge != null) {
    v = Math.min(v, bounds.seriesMaxAge);
  }
  if (bounds.seriesMinAge != null && bounds.seriesMaxAge != null) {
    if (field === 'min') v = Math.min(v, bounds.seriesMaxAge);
    if (field === 'max') v = Math.max(v, bounds.seriesMinAge);
  }
  return v;
}