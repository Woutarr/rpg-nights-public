import type { SessionEventSummary } from '@/lib/api/endpoints/nights';

export const ACTIVITY_SERIES_KEYS = ['signups', 'cancellations', 'no_shows'] as const;

export type ActivitySeriesKey = (typeof ACTIVITY_SERIES_KEYS)[number];

export type ActivityChartBucket = {
  periodStart: string;
  signups: number;
  cancellations: number;
  no_shows: number;
};

export type ChartGrain = 'daily' | 'weekly' | 'monthly';

export function activityBucketsForGrain(
  summary: SessionEventSummary | null | undefined,
  grain: ChartGrain
): ActivityChartBucket[] {
  if (!summary) return [];
  if (grain === 'daily') {
    return summary.daily.map((row) => ({
      periodStart: row.day,
      signups: row.signups,
      cancellations: row.cancellations,
      no_shows: row.no_shows,
    }));
  }
  if (grain === 'monthly') {
    return summary.monthly.map((row) => ({
      periodStart: row.month_start,
      signups: row.signups,
      cancellations: row.cancellations,
      no_shows: row.no_shows,
    }));
  }
  return summary.weekly.map((row) => ({
    periodStart: row.week_start,
    signups: row.signups,
    cancellations: row.cancellations,
    no_shows: row.no_shows,
  }));
}

export function activityChartMax(buckets: ActivityChartBucket[]): number {
  let max = 1;
  for (const row of buckets) {
    for (const key of ACTIVITY_SERIES_KEYS) {
      max = Math.max(max, row[key]);
    }
  }
  return max;
}

export function barHeightPercent(value: number, max: number): number {
  if (max <= 0 || value <= 0) return 0;
  return (value / max) * 100;
}

export function formatPeriodLabel(periodStart: string, grain: ChartGrain): string {
  const d = new Date(`${periodStart}T12:00:00`);
  if (Number.isNaN(d.getTime())) return periodStart;
  if (grain === 'monthly') {
    return d.toLocaleDateString(undefined, { month: 'short', year: '2-digit' });
  }
  return d.toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
}