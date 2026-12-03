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
import { downloadCsvRows } from '@/lib/csv';
import { filterRowsBySearch, paginateRows, sortRows } from '@/lib/clientList';
import { formatDate, formatTime } from '@/lib/utils';

function defaultDateTo() {
  return new Date().toISOString().slice(0, 10);
}

function defaultDateFrom() {
  const d = new Date();
  d.setDate(d.getDate() - 90);
  return d.toISOString().slice(0, 10);
}

function toUtcIso(dateStr: string, endOfDay: boolean) {
  const suffix = endOfDay ? 'T23:59:59.999Z' : 'T00:00:00.000Z';
  return new Date(`${dateStr}${suffix}`).toISOString();
}

export default function AdminSessionLogPage() {
  const t = useTranslations('SuperAdmin.sessionLog');
  const tc = useTranslations('Common');
  const { lockedOrgId, isAllOrganizations } = useAdminOrgScope();

  const [dateFrom, setDateFrom] = useState(defaultDateFrom);
  const [dateTo, setDateTo] = useState(defaultDateTo);
  const [actionFilter, setActionFilter] = useState('');
  const [search, setSearch] = useState('');
  const [rows, setRows] = useState<SessionEventEntry[]>([]);
  const [total, setTotal] = useState(0);
  const [summary, setSummary] = useState<SessionEventSummary | null>(null);
  const [skip, setSkip] = useState(0);
  const [pageSize, setPageSize] = useState(50);
  const [loading, setLoading] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [sort, setSort] = useState('-created_at');
  const [playerSearch, setPlayerSearch] = useState('');
  const [playerSort, setPlayerSort] = useState('-no_shows');
  const [playerSkip, setPlayerSkip] = useState(0);
  const [playerPageSize, setPlayerPageSize] = useState(25);

  useEffect(() => {
    setSkip(0);
  }, [lockedOrgId, dateFrom, dateTo, actionFilter, search, sort]);

  const load = useCallback(async () => {
    if (!lockedOrgId) {
      setRows([]);
      setTotal(0);
      setSummary(null);
      return;
    }
    setLoading(true);
    const params = {
      date_from: toUtcIso(dateFrom, false),
      date_to: toUtcIso(dateTo, true),
      action: actionFilter || undefined,
      search: search.trim() || undefined,
      sort,
      skip,
      limit: pageSize,
    };
    const [listRes, summaryRes] = await Promise.all([
      nightsApi.listAdminSessionEvents(lockedOrgId, params),
      nightsApi.getAdminSessionEventSummary(
        lockedOrgId,
        toUtcIso(dateFrom, false),
        toUtcIso(dateTo, true)
      ),
    ]);
    if (listRes.data) {
      setRows(listRes.data.items);
      setTotal(listRes.data.total);
    }
    if (summaryRes.data) {
      setSummary(summaryRes.data);
    }
    setLoading(false);
  }, [lockedOrgId, dateFrom, dateTo, actionFilter, search, sort, skip, pageSize]);

  useEffect(() => {
    void load();
  }, [load]);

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
        cell: (row) => row.action,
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
          return '—';
        },
      },
    ];
  }, [t]);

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

  const filteredPlayers = useMemo(() => {
    const base = summary?.players ?? [];
    const searched = filterRowsBySearch(base, playerSearch, (row) => row.player_name);
    return sortRows(searched, playerSort, (row, key) => {
      if (key === 'player_name') return row.player_name;
      return row[key as 'signups' | 'cancellations' | 'no_shows'] ?? 0;
    });
  }, [summary?.players, playerSearch, playerSort]);

  const playerPageRows = useMemo(
    () => paginateRows(filteredPlayers, playerSkip, playerPageSize),
    [filteredPlayers, playerSkip, playerPageSize]
  );

  const downloadCsv = async () => {
    if (!lockedOrgId) return;
    setDownloading(true);
    try {
      await nightsApi.downloadAdminSessionEventsCsv(lockedOrgId, {
        date_from: toUtcIso(dateFrom, false),
        date_to: toUtcIso(dateTo, true),
        action: actionFilter || undefined,
        search: search.trim() || undefined,
        sort,
      });
    } finally {
      setDownloading(false);
    }
  };

  const weeklyMax = useMemo(() => {
    if (!summary?.weekly.length) return 1;
    return Math.max(
      1,
      ...summary.weekly.map((w) =>
        Math.max(w.signups, w.cancellations, w.no_shows)
      )
    );
  }, [summary]);

  return (
    <div className="space-y-6">
      <AdminPageHeader
        title={t('title')}
        description={t('description')}
        actions={
          lockedOrgId ? (
            <Button
              type="button"
              variant="outline"
              disabled={downloading}
              onClick={() => void downloadCsv()}
            >
              {t('downloadCsv')}
            </Button>
          ) : null
        }
      />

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
                  {value as number}
                </p>
              </Card>
            ))}
          </div>

          <Card className="p-4 space-y-4">
            <div className="flex flex-wrap gap-3">
              <Input
                type="date"
                label={t('dateFrom')}
                value={dateFrom}
                onChange={(e) => setDateFrom(e.target.value)}
              />
              <Input
                type="date"
                label={t('dateTo')}
                value={dateTo}
                onChange={(e) => setDateTo(e.target.value)}
              />
              <Select
                label={t('filterEvent')}
                value={actionFilter}
                onChange={(e) => setActionFilter(e.target.value)}
                options={actionOptions}
              />
              <Input
                label={t('search')}
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder={t('searchPlaceholder')}
              />
            </div>

            <div>
              <h2 className="text-sm font-medium text-slate-900 dark:text-white mb-3">
                {t('weeklyTrend')}
              </h2>
              {summary?.weekly.length ? (
                <ul className="space-y-2">
                  {summary.weekly.map((week) => (
                    <li key={week.week_start} className="text-sm">
                      <div className="flex justify-between text-slate-600 dark:text-slate-300 mb-1">
                        <span>{week.week_start}</span>
                        <span>
                          {t('weekTotals', {
                            signups: week.signups,
                            cancellations: week.cancellations,
                            noShows: week.no_shows,
                          })}
                        </span>
                      </div>
                      <div className="flex h-3 gap-0.5 rounded overflow-hidden bg-slate-100 dark:bg-slate-800">
                        <div
                          className="bg-emerald-500"
                          style={{
                            width: `${(week.signups / weeklyMax) * 100}%`,
                          }}
                          title={t('statSignups')}
                        />
                        <div
                          className="bg-amber-500"
                          style={{
                            width: `${(week.cancellations / weeklyMax) * 100}%`,
                          }}
                          title={t('statCancellations')}
                        />
                        <div
                          className="bg-red-500"
                          style={{
                            width: `${(week.no_shows / weeklyMax) * 100}%`,
                          }}
                          title={t('statNoShows')}
                        />
                      </div>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-slate-500">{t('emptyWeekly')}</p>
              )}
            </div>
          </Card>

          {summary?.players.length ? (
            <Card className="p-4 space-y-3">
              <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                <h2 className="text-sm font-medium text-slate-900 dark:text-white">
                  {t('playerRollup')}
                </h2>
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  onClick={() =>
                    downloadCsvRows(
                      ['player', 'signups', 'cancellations', 'no_shows'],
                      filteredPlayers.map((row) => [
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
              </div>
              <Input
                label={t('search')}
                value={playerSearch}
                onChange={(e) => {
                  setPlayerSearch(e.target.value);
                  setPlayerSkip(0);
                }}
                placeholder={t('searchPlaceholder')}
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
                total={filteredPlayers.length}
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
          ) : null}

          {loading ? (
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
        </>
      )}
    </div>
  );
}