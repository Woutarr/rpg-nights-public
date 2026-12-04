'use client';

import {
  ACTIVITY_SERIES_KEYS,
  type ActivityChartBucket,
  type ActivitySeriesKey,
  type ChartGrain,
  activityChartMax,
  barHeightPercent,
  formatPeriodLabel,
} from '@/lib/sessionLogActivityChart';

export type SessionLogActivityChartLabels = {
  chartTitle: string;
  emptyChart: string;
  statSignups: string;
  statCancellations: string;
  statNoShows: string;
};

type SessionLogActivityChartProps = {
  buckets: ActivityChartBucket[];
  grain: ChartGrain;
  chartDateHint: string;
  labels: SessionLogActivityChartLabels;
};

const SERIES_STYLES: Record<ActivitySeriesKey, string> = {
  signups: 'bg-emerald-500',
  cancellations: 'bg-amber-500',
  no_shows: 'bg-red-500',
};

const LABEL_KEY: Record<ActivitySeriesKey, keyof SessionLogActivityChartLabels> = {
  signups: 'statSignups',
  cancellations: 'statCancellations',
  no_shows: 'statNoShows',
};

const CHART_HEIGHT_PX = 120;
const COLUMN_MIN_WIDTH_PX = 56;

export function SessionLogActivityChart({
  buckets,
  grain,
  chartDateHint,
  labels,
}: SessionLogActivityChartProps) {
  const max = activityChartMax(buckets);

  if (!buckets.length) {
    return (
      <p className="text-sm text-slate-500 dark:text-slate-400">{labels.emptyChart}</p>
    );
  }

  return (
    <div className="space-y-3" data-testid="session-log-activity-chart">
      <div>
        <h3 className="text-sm font-medium text-slate-900 dark:text-white">
          {labels.chartTitle}
        </h3>
        <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">{chartDateHint}</p>
      </div>
      <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-600 dark:text-slate-300">
        {ACTIVITY_SERIES_KEYS.map((key) => (
          <li key={key} className="flex items-center gap-1.5">
            <span
              className={`inline-block h-2.5 w-2.5 rounded-sm ${SERIES_STYLES[key]}`}
              aria-hidden
            />
            {labels[LABEL_KEY[key]]}
          </li>
        ))}
      </ul>
      <div className="overflow-x-auto pb-1">
        <div
          className="flex items-end gap-2"
          style={{ minWidth: buckets.length * COLUMN_MIN_WIDTH_PX }}
        >
          {buckets.map((row) => {
            const label = formatPeriodLabel(row.periodStart, grain);
            return (
              <div
                key={row.periodStart}
                data-testid="activity-chart-column"
                className="flex flex-col items-center gap-1 shrink-0"
                style={{ width: COLUMN_MIN_WIDTH_PX }}
                title={row.periodStart}
              >
                <div
                  className="flex items-end justify-center gap-0.5 w-full border-b border-slate-200 dark:border-slate-700"
                  style={{ height: CHART_HEIGHT_PX }}
                >
                  {ACTIVITY_SERIES_KEYS.map((key) => {
                    const value = row[key];
                    const pct = barHeightPercent(value, max);
                    const seriesLabel = labels[LABEL_KEY[key]];
                    return (
                      <div
                        key={key}
                        className="flex flex-col justify-end h-full w-2.5"
                        title={`${label} · ${seriesLabel}: ${value}`}
                      >
                        <div
                          className={`w-full rounded-t-sm ${SERIES_STYLES[key]}`}
                          style={{
                            height: `${pct}%`,
                            minHeight: value > 0 ? 2 : 0,
                          }}
                          role="img"
                          aria-label={`${label}: ${seriesLabel} ${value}`}
                        />
                      </div>
                    );
                  })}
                </div>
                <span className="text-[10px] text-slate-500 dark:text-slate-400 text-center leading-tight max-w-full truncate px-0.5">
                  {label}
                </span>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}