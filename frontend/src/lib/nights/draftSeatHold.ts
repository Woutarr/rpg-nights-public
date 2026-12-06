/**
 * Mirrors backend `draft_hold_deadline` / effective hold end at reservation time (UTC).
 * @see backend/app/services/night/draft_seat_hold.py
 */

const MS_TWO_DAYS = 2 * 24 * 60 * 60 * 1000;
const MS_TWO_HOURS = 2 * 60 * 60 * 1000;

/**
 * When a draft reserves a room table at `reservedAt`, the table stops being held at this instant (exclusive).
 */
export function draftHoldEndsAt(
  occurrenceStartsAt: Date,
  reservedAt: Date = new Date()
): Date {
  const msUntilOcc = occurrenceStartsAt.getTime() - reservedAt.getTime();
  if (msUntilOcc <= MS_TWO_DAYS) {
    return new Date(reservedAt.getTime() + MS_TWO_HOURS);
  }
  const farDeadline = reservedAt.getTime() + MS_TWO_DAYS;
  const nearWindowStart = occurrenceStartsAt.getTime() - MS_TWO_DAYS;
  if (nearWindowStart < farDeadline) {
    const nearBranchCap = reservedAt.getTime() + MS_TWO_HOURS;
    return new Date(
      nearWindowStart > nearBranchCap ? nearWindowStart : nearBranchCap
    );
  }
  return new Date(farDeadline);
}

export function isDraftHoldActive(
  occurrenceStartsAt: Date,
  reservedAt: Date,
  now: Date = new Date()
): boolean {
  return now.getTime() < draftHoldEndsAt(occurrenceStartsAt, reservedAt).getTime();
}