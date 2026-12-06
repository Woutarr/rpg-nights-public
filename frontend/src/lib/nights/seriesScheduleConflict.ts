import type { ApiError } from '@/lib/api/types';

export interface SeriesOverlapSessionPreview {
  night_table_id: string;
  title: string;
  occurrence_starts_at: string;
}

export interface SeriesScheduleConflict {
  other_series_id?: string;
  other_series_name?: string;
  series_id?: string;
  series_name?: string;
  shared_spots: {
    label: string;
    venue_id?: string | null;
    room_id?: string | null;
    room_table_id?: string | null;
  }[];
  colliding_dates: string[];
  sessions_cancelled_if_close_own: SeriesOverlapSessionPreview[];
  sessions_cancelled_if_close_other: SeriesOverlapSessionPreview[];
}

export interface SeriesOverlapResolution {
  action: 'close_own' | 'close_other';
  other_series_id: string;
}

export function parseScheduleConflicts(
  error: ApiError | null | undefined
): SeriesScheduleConflict[] | null {
  if (!error || error.status !== 409) return null;
  const detail = error.detail;
  if (!detail || typeof detail !== 'object' || Array.isArray(detail)) return null;
  const conflicts = (detail as { conflicts?: unknown }).conflicts;
  if (!Array.isArray(conflicts)) return null;
  return conflicts as SeriesScheduleConflict[];
}

export function toApiTime(value: string): string {
  const trimmed = value.trim();
  if (/^\d{2}:\d{2}$/.test(trimmed)) {
    return `${trimmed}:00`;
  }
  return trimmed;
}

export function timeInputFromApi(value: string): string {
  return value.slice(0, 5);
}