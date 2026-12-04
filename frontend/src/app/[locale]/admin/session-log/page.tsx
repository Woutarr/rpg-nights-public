'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import { useTranslations } from 'next-intl';
import {
  nightsApi,
  type SessionEventEntry,
  type SessionEventSummary,
} from '@/lib/api/endpoints/nights';
import { Button, Card, Input, Select } from '@/components/ui';
import { DataGrid, type DataGridColumn } from '@/components/ui/DataGrid';
import { useAdminOrgScope } from '@/hooks/useAdminOrgScope';
import { AdminPageHeader } from '@/components/admin/AdminPageHeader';
import { FilterBar, FilterBarActions, FilterField } from '@/components/admin/FilterBar';
import { SessionLogActivityChart } from '@/components/admin/SessionLogActivityChart';
import { downloadCsvRows } from '@/lib/csv';
import { paginateRows, sortRows } from '@/lib/clientList';
import {
  activityBucketsForGrain,
  type ChartGrain,
} from '@/lib/sessionLogActivityChart';
import { formatDate, formatTime } from '@/lib/utils';

function toUtcIso(dateStr: string, endOfDay: boolean) {
  const suffix = endOfDay ? 'T23:59:59.999Z' : 'T00:00:00.000Z';
  return new Date(`${dateStr}${suffix}`).toISOString();
}

const CHART_GRAIN_OPTIONS = ['daily', 'weekly', 'monthly'] as const;

const EVENT_SORT_OPTIONS = [
  '-created_at',
  'created_at',
  'action',
  '-action',
  'player_name',
  '-player_name',
  'table_title',
  '-table_title',
] as const;

export default function AdminSessionLogPage() {
  const t = useTranslations('SuperAdmin.sessionLog');
  const tc = useTranslations('Common');
  const { lockedOrgId, isAllOrganizations } = useAdminOrgScope();

  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [actionFilter, setActionFilter] = useState('');
  const [search, setSearch] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [rows, setRows] = useState<SessionEventEntry[]>([]);
  const [total, setTotal] = useState(0);
  const [summary, setSummary] = useState<SessionEventSummary | null>(null);
  const [skip, setSkip] = useState(0);
  const [pageSize, setPageSize] = useState(50);
  const [summaryLoading, setSummaryLoading] = useState(false);
  const [eventsLoading, setEventsLoading] = useState(false);
  const [eventsDownloading, setEventsDownloading] = useState(false);
  const [sort, setSort] = useState('-created_at');
  const [playerSearch, setPlayerSearch] = useState('');
  const [debouncedPlayerSearch, setDebouncedPlayerSearch] = useState('');
  const [chartGrain, setChartGrain] = useState<ChartGrain>('weekly');
  const [playerSort, setPlayerSort] = useState('-no_shows');
  const [playerSkip, setPlayerSkip] = useState(0);
  const [playerPageSize, setPlayerPageSize] = useState(25);

  useEffect(() => {
    const handle = setTimeout(() => setDebouncedSearch(search.trim()), 300);
    return () => clearTimeout(handle);
  }, [search]);

  useEffect(() => {
    const handle = setTimeout(() => setDebouncedPlayerSearch(playerSearch.trim()), 300);
    return () => clearTimeout(handle);
  }, [playerSearch]);

  useEffect(() => {
    setSkip(0);
  }, [lockedOrgId, dateFrom, dateTo, actionFilter, debouncedSearch, sort]);

  useEffect(() => {
    setPlayerSkip(0);
  }, [lockedOrgId, dateFrom, dateTo, debouncedPlayerSearch, playerSort]);

  const dateRangeParams = useMemo(
    () => ({
      date_from: dateFrom ? toUtcIso(dateFrom, false) : undefined,
      date_to: dateTo ? toUtcIso(dateTo, true) : undefined,
    }),
    [dateFrom, dateTo]
  );

  const loadSummary = useCallback(async () => {
    if (!lockedOrgId) {
      setSummary(null);
      return;
    }
    setSummaryLoading(true);
    const summaryRes = await nightsApi.getAdminSessionEventSummary(
      lockedOrgId,
      dateRangeParams.date_from,
      dateRangeParams.date_to,
      debouncedPlayerSearch || undefined
    );
    if (summaryRes.data) {
      setSummary(summaryRes.data);
    }
    setSummaryLoading(false);
  }, [lockedOrgId, dateRangeParams, debouncedPlayerSearch]);

  const loadEvents = useCallback(async () => {
    if (!lockedOrgId) {
      setRows([]);
      setTotal(0);
      return;
    }
    setEventsLoading(true);
    const listRes = await nightsApi.listAdminSessionEvents(lockedOrgId, {
      ...dateRangeParams,
      action: actionFilter || undefined,
      search: debouncedSearch || undefined,
      sort,
      skip,
      limit: pageSize,
    });
    if (listRes.data) {
      setRows(listRes.data.items);
      setTotal(listRes.data.total);
    }
    setEventsLoading(false);
  }, [lockedOrgId, dateRangeParams, actionFilter, debouncedSearch, sort, skip, pageSize]);

  useEffect(() => {
    void loadSummary();
  }, [loadSummary]);

  useEffect(() => {
    void loadEvents();
  }, [loadEvents]);

  const actionOptions = useMemo(
    () => [
      { value: '', label: t('filterAllEvents') },
      { value: 'booking.confirmed', label: t('eventSignup') },
      { value: 'booking.cancelled', label: t('eventCancel') },
      { value: 'booking.no_show', label: t('eventNoShow') },
      { value: 'table.status_changed', label: t('eventStatus') },
    ],
    [t]
  );

  const eventSortOptions = useMemo(
    () => [
      { value: '-created_at', label: t('sortNewest') },
      { value: 'created_at', label: t('sortOldest') },
      { value: 'action', label: t('sortEvent') },
      { value: 'player_name', label: t('sortPlayer') },
      { value: 'table_title', label: t('sortTable') },
    ],
    [t]
  );

  const actionLabelByKey = useMemo(
    () =>
      ({
        'booking.confirmed': t('eventSignup'),
        'booking.cancelled': t('eventCancel'),
        'booking.no_show': t('eventNoShow'),
        'table.status_changed': t('eventStatus'),
      }) satisfies Record<
        | 'booking.confirmed'
        | 'booking.cancelled'
        | 'booking.no_show'
        | 'table.status_changed',
        string
      >,
    [t]
  );

  const formatAction = useCallback(
    (action: string) =>
      action in actionLabelByKey
        ? actionLabelByKey[action as keyof typeof actionLabelByKey]
        : action,
    [actionLabelByKey]
  );

  const columns = useMemo((): DataGridColumn<SessionEventEntry>[] => {
    return [
      {
        id: 'when',
        header: t('colWhen'),
        sortable: true,
        sortKey: 'created_at',
        cell: (row) => (
          <span>
            {formatDate(row.created_at)} {formatTime(row.created_at)}
          </span>
        ),
      },
      {
        id: 'action',
        header: t('colEvent'),
        sortable: true,
        sortKey: 'action',
        cell: (row) => formatAction(row.action),
      },
      {
        id: 'player',
        header: t('colPlayer'),
        sortable: true,
        sortKey: 'player_name',
        cell: (row) => row.player_name || '—',
      },
      {
        id: 'table',
        header: t('colTable'),
        sortable: true,
        sortKey: 'table_title',
        cell: (row) => row.table_title || '—',
      },
      { id: 'actor', header: t('colActor'), cell: (row) => row.actor_name },
      {
        id: 'change',
        header: t('colChange'),
        cell: (row) => {
          if (row.status_before || row.status_after) {
            return `${row.status_before || '—'} → ${row.status_after || '—'}`;
          }
          return t('changeNone');
        },
      },
    ];
  }, [t, formatAction]);

  type PlayerRollup = SessionEventSummary['players'][0];

  const playerColumns = useMemo((): DataGridColumn<PlayerRollup>[] => {
    return [
      {
        id: 'name',
        header: t('colPlayer'),
        sortable: true,
        sortKey: 'player_name',
        cell: (row) => row.player_name,
      },
      {
        id: 'signups',
        header: t('statSignups'),
        sortable: true,
        sortKey: 'signups',
        cell: (row) => row.signups,
      },
      {
        id: 'cancellations',
        header: t('statCancellations'),
        sortable: true,
        sortKey: 'cancellations',
        cell: (row) => row.cancellations,
      },
      {
        id: 'no_shows',
        header: t('statNoShows'),
        sortable: true,
        sortKey: 'no_shows',
        cell: (row) => row.no_shows,
      },
    ];
  }, [t]);

  const sortedPlayers = useMemo(() => {
    const base = summary?.players ?? [];
    return sortRows(base, playerSort, (row, key) => {
      if (key === 'player_name') return row.player_name;
      return row[key as 'signups' | 'cancellations' | 'no_shows'] ?? 0;
    });
  }, [summary?.players, playerSort]);

  const chartBuckets = useMemo(
    () => activityBucketsForGrain(summary, chartGrain),
    [summary, chartGrain]
  );

  const chartGrainOptions = useMemo(
    () => [
      { value: 'daily', label: t('chartGrainDaily') },
      { value: 'weekly', label: t('chartGrainWeekly') },
      { value: 'monthly', label: t('chartGrainMonthly') },
    ],
    [t]
  );

  const playerPageRows = useMemo(
    () => paginateRows(sortedPlayers, playerSkip, playerPageSize),
    [sortedPlayers, playerSkip, playerPageSize]
  );

  const chartDateHint = useMemo(() => {
    if (dateFrom && dateTo) {
      return t('chartDateHint', { from: dateFrom, to: dateTo });
    }
    if (dateFrom) {
      return t('chartDateHint', { from: dateFrom, to: '…' });
    }
    if (dateTo) {
      return t('chartDateHint', { from: '…', to: dateTo });
    }
    return t('chartDateHintAll');
  }, [dateFrom, dateTo, t]);

  const chartTitleByGrain = useMemo(
    () =>
      ({
        daily: t('dailyTrend'),
        weekly: t('weeklyTrend'),
        monthly: t('monthlyTrend'),
      }) satisfies Record<ChartGrain, string>,
    [t]
  );

  const chartLabels = useMemo(
    () => ({
      chartTitle: chartTitleByGrain[chartGrain],
      emptyChart: t('emptyWeekly'),
      statSignups: t('statSignups'),
      statCancellations: t('statCancellations'),
      statNoShows: t('statNoShows'),
    }),
    [t, chartGrain, chartTitleByGrain]
  );

  const downloadEventsCsv = async () => {
    if (!lockedOrgId) return;
    setEventsDownloading(true);
    try {
      await nightsApi.downloadAdminSessionEventsCsv(lockedOrgId, {
        ...dateRangeParams,
        action: actionFilter || undefined,
        search: debouncedSearch || undefined,
        sort,
      });
    } finally {
      setEventsDownloading(false);
    }
  };

  return (
    <div className="space-y-6">
      <AdminPageHeader title={t('title')} description={t('description')} />

      {!lockedOrgId || isAllOrganizations ? (
        <Card className="p-4 text-slate-600 dark:text-slate-300">{t('selectOrgHint')}</Card>
      ) : (
        <>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {[
              ['statSignups', summary?.totals.signups ?? 0],
              ['statCancellations', summary?.totals.cancellations ?? 0],
              ['statNoShows', summary?.totals.no_shows ?? 0],
              ['statSessionsUnpaid', summary?.totals.sessions_closed_unpaid ?? 0],
            ].map(([key, value]) => (
              <Card key={key as string} className="p-4">
                <p className="text-sm text-slate-500 dark:text-slate-400">
                  {t(key as 'statSignups')}
                </p>
                <p className="text-2xl font-semibold text-slate-900 dark:text-white">
                  {summaryLoading && !summary ? '…' : (value as number)}
                </p>
              </Card>
            ))}
          </div>

          <Card className="p-4 space-y-4" data-testid="session-log-player-section">
            <div data-testid="session-log-date-filters">
              <FilterBar>
                <FilterField size="date">
                  <Input
                    type="date"
                    label={t('dateFrom')}
                    value={dateFrom}
                    onChange={(e) => setDateFrom(e.target.value)}
                  />
                </FilterField>
                <FilterField size="date">
                  <Input
                    type="date"
                    label={t('dateTo')}
                    value={dateTo}
                    onChange={(e) => setDateTo(e.target.value)}
                  />
                </FilterField>
                <FilterField size="search">
                  <Input
                    label={t('search')}
                    value={playerSearch}
                    onChange={(e) => {
                      setPlayerSearch(e.target.value);
                      setPlayerSkip(0);
                    }}
                    placeholder={t('searchPlaceholderRollup')}
                  />
                </FilterField>
                <FilterField size="select">
                  <Select
                    label={t('chartGrain')}
                    value={CHART_GRAIN_OPTIONS.includes(chartGrain) ? chartGrain : 'weekly'}
                    onChange={(e) => setChartGrain(e.target.value as ChartGrain)}
                    options={chartGrainOptions}
                  />
                </FilterField>
                <FilterBarActions>
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    className="min-h-[44px]"
                    onClick={() =>
                      downloadCsvRows(
                        ['player', 'signups', 'cancellations', 'no_shows'],
                        sortedPlayers.map((row) => [
                          row.player_name,
                          row.signups,
                          row.cancellations,
                          row.no_shows,
                        ]),
                        'session-log-players.csv'
                      )
                    }
                  >
                    {t('downloadCsv')}
                  </Button>
                </FilterBarActions>
              </FilterBar>
            </div>
            <SessionLogActivityChart
              buckets={chartBuckets}
              grain={chartGrain}
              chartDateHint={chartDateHint}
              labels={chartLabels}
            />
            <DataGrid
              columns={playerColumns}
              rows={playerPageRows}
              rowKey={(row) => row.player_user_id}
              sort={playerSort}
              onSortChange={(s) => {
                setPlayerSort(s);
                setPlayerSkip(0);
              }}
              total={sortedPlayers.length}
              skip={playerSkip}
              pageSize={playerPageSize}
              onPageChange={setPlayerSkip}
              onPageSizeChange={(size) => {
                setPlayerPageSize(size);
                setPlayerSkip(0);
              }}
              emptyMessage={t('empty')}
              previousLabel={tc('previous')}
              nextLabel={tc('next')}
            />
          </Card>

          <Card className="p-4 space-y-4" data-testid="session-log-events">
            <h2 className="text-sm font-medium text-slate-900 dark:text-white">{t('eventsTitle')}</h2>
            <FilterBar>
              <FilterField size="select">
                <Select
                  label={t('filterEvent')}
                  value={actionFilter}
                  onChange={(e) => setActionFilter(e.target.value)}
                  options={actionOptions}
                />
              </FilterField>
              <FilterField size="search">
                <Input
                  label={t('search')}
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder={t('searchPlaceholderEvents')}
                />
              </FilterField>
              <FilterField size="select">
                <Select
                  label={t('sortBy')}
                  value={EVENT_SORT_OPTIONS.includes(sort as (typeof EVENT_SORT_OPTIONS)[number]) ? sort : '-created_at'}
                  onChange={(e) => {
                    setSort(e.target.value);
                    setSkip(0);
                  }}
                  options={eventSortOptions}
                />
              </FilterField>
              <FilterBarActions>
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  className="min-h-[44px]"
                  disabled={eventsDownloading}
                  onClick={() => void downloadEventsCsv()}
                >
                  {t('downloadCsv')}
                </Button>
              </FilterBarActions>
            </FilterBar>
            {eventsLoading ? (
              <p className="text-sm text-slate-600 dark:text-slate-300">{tc('loading')}</p>
            ) : null}
            <DataGrid
              columns={columns}
              rows={rows}
              rowKey={(row) => row.id}
              sort={sort}
              onSortChange={(s) => {
                setSort(s);
                setSkip(0);
              }}
              total={total}
              skip={skip}
              pageSize={pageSize}
              onPageChange={setSkip}
              onPageSizeChange={(size) => {
                setPageSize(size);
                setSkip(0);
              }}
              emptyMessage={t('empty')}
              previousLabel={tc('previous')}
              nextLabel={tc('next')}
              pageSummary={(from, to, tot) => t('pageSummary', { from, to, total: tot })}
            />
          </Card>
        </>
      )}
    </div>
  );
}