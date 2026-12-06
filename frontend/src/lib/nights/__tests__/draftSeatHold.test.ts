import { draftHoldEndsAt, isDraftHoldActive } from '../draftSeatHold';

const HOUR = 60 * 60 * 1000;
const DAY = 24 * HOUR;

describe('draftHoldEndsAt', () => {
  const reservedAt = new Date('2026-03-01T12:00:00.000Z');

  it('uses two-day hold when occurrence is more than four days away', () => {
    const occStart = new Date(reservedAt.getTime() + 7 * DAY);
    expect(draftHoldEndsAt(occStart, reservedAt)).toEqual(
      new Date(reservedAt.getTime() + 2 * DAY)
    );
  });

  it('expires after two days for far occurrence', () => {
    const occStart = new Date(reservedAt.getTime() + 7 * DAY);
    const afterExpiry = new Date(reservedAt.getTime() + 2 * DAY + 1000);
    expect(
      isDraftHoldActive(occStart, reservedAt, afterExpiry)
    ).toBe(false);
  });

  it('uses two-hour hold when occurrence is within forty-eight hours', () => {
    const occStart = new Date(reservedAt.getTime() + 30 * HOUR);
    expect(draftHoldEndsAt(occStart, reservedAt)).toEqual(
      new Date(reservedAt.getTime() + 2 * HOUR)
    );
  });

  it('shortens to near-window entry when occurrence is between two and four days away', () => {
    const occStart = new Date(reservedAt.getTime() + 3 * DAY);
    const nearWindowStart = new Date(occStart.getTime() - 2 * DAY);
    expect(draftHoldEndsAt(occStart, reservedAt)).toEqual(nearWindowStart);
    expect(isDraftHoldActive(occStart, reservedAt, nearWindowStart)).toBe(false);
  });

  it('uses two hours when occurrence is just beyond forty-eight hours', () => {
    const occStart = new Date(reservedAt.getTime() + 2 * DAY + 2 * HOUR);
    expect(draftHoldEndsAt(occStart, reservedAt)).toEqual(
      new Date(reservedAt.getTime() + 2 * HOUR)
    );
  });
});