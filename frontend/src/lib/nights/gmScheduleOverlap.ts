import type { ApiError } from '@/lib/api/types';

/** True when the API rejected publish because the GM already hosts an overlapping night. */
export function isGmScheduleOverlapError(
  error: ApiError | null | undefined
): boolean {
  if (!error || error.status !== 409) return false;
  return error.detail === 'gm_schedule_overlap';
}