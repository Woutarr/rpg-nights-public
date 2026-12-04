import {
  activityBucketsForGrain,
  activityChartMax,
  barHeightPercent,
} from '@/lib/sessionLogActivityChart';

describe('sessionLogActivityChart', () => {
  const summary = {
    totals: {},
    daily: [
      {
        day: '2026-01-01',
        signups: 3,
        cancellations: 0,
        no_shows: 0,
        status_changes: 0,
      },
    ],
    weekly: [
      {
        week_start: '2025-12-29',
        signups: 3,
        cancellations: 1,
        no_shows: 0,
        status_changes: 0,
      },
    ],
    monthly: [
      {
        month_start: '2026-01-01',
        signups: 3,
        cancellations: 1,
        no_shows: 2,
        status_changes: 0,
      },
    ],
    players: [],
  };

  it('maps each grain to activity buckets', () => {
    expect(activityBucketsForGrain(summary, 'daily')[0].periodStart).toBe('2026-01-01');
    expect(activityBucketsForGrain(summary, 'weekly')[0].periodStart).toBe('2025-12-29');
    expect(activityBucketsForGrain(summary, 'monthly')[0].periodStart).toBe('2026-01-01');
  });

  it('scales each bar to at most 100% of chart height', () => {
    const buckets = activityBucketsForGrain(summary, 'monthly');
    const max = activityChartMax(buckets);
    expect(max).toBe(3);
    expect(barHeightPercent(3, max)).toBe(100);
    expect(barHeightPercent(2, max)).toBeCloseTo(66.666, 1);
    expect(barHeightPercent(0, max)).toBe(0);
  });
});