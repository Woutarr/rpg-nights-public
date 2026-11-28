'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import { useTranslations } from 'next-intl';
import {
  nightsApi,
  NightHistoryAdminRow,
  OrganizationSummary,
} from '@/lib/api';
import { organizationsApi } from '@/lib/api/endpoints/organizations';
import { Card, Input, Select, Button } from '@/components/ui';
import { DataGrid, type DataGridColumn } from '@/components/ui/DataGrid';
import { useAdminOrgScope } from '@/hooks/useAdminOrgScope';
import { AdminPageHeader } from '@/components/admin/AdminPageHeader';
import { SessionHistoryDetailModal } from '@/components/nights/SessionHistoryDetailModal';
import { formatDate, formatTime } from '@/lib/utils';

export default function AdminHistoryPage() {
  const t = useTranslations('SuperAdmin.history');
  const tc = useTranslations('Common');
  const { isSuperAdmin, showOrgPicker, activeOrganizationId } = useAdminOrgScope();

  const [rows, setRows] = useState<NightHistoryAdminRow[]>([]);
  const [total, setTotal] = useState(0);
  const [skip, setSkip] = useState(0);
  const [pageSize, setPageSize] = useState(50);
  const [sort, setSort] = useState('-starts_at');
  const [search, setSearch] = useState('');
  const [orgFilter, setOrgFilter] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [organizations, setOrganizations] = useState<OrganizationSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [detailId, setDetailId] = useState<string | null>(null);

  useEffect(() => {
    if (isSuperAdmin) {
      organizationsApi.listAdmin().then((r) => r.data && setOrganizations(r.data));
    }
  }, [isSuperAdmin]);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    const orgId = showOrgPicker ? orgFilter || undefined : activeOrganizationId || undefined;
    const res = await nightsApi.listAdminHistory({
      search: search || undefined,
      organization_id: orgId,
      date_from: dateFrom ? `${dateFrom}T00:00:00Z` : undefined,
      date_to: dateTo ? `${dateTo}T23:59:59Z` : undefined,
      skip,
      limit: pageSize,
      sort,
    });
    if (res.error) setError(res.error.message);
    else if (res.data) {
      setRows(res.data.items);
      setTotal(res.data.total);
    }
    setLoading(false);
  }, [search, orgFilter, dateFrom, dateTo, skip, pageSize, sort, showOrgPicker, activeOrganizationId]);

  useEffect(() => {
    load();
  }, [load]);

  const orgOptions = useMemo(
    () => [
      { value: '', label: t('allOrganizations') },
      ...organizations.map((o) => ({ value: o.id, label: o.name })),
    ],
    [organizations, t]
  );

  const columns = useMemo((): DataGridColumn<NightHistoryAdminRow>[] => {
    const cols: DataGridColumn<NightHistoryAdminRow>[] = [
      {
        id: 'date',
        header: t('colDate'),
        sortable: true,
        sortKey: 'starts_at',
        cell: (row) =>
          row.occurrence_starts_at
            ? `${formatDate(row.occurrence_starts_at, row.organization_timezone)} ${formatTime(
                row.occurrence_starts_at,
                row.organization_timezone
              )}`
            : '—',
        mobileLabel: t('colDate'),
      },
    ];
    if (isSuperAdmin) {
      cols.push({
        id: 'org',
        header: t('colOrg'),
        hideOnMobile: false,
        cell: (row) => row.organization_name,
      });
    }
    cols.push(
      {
        id: 'title',
        header: t('colTitle'),
        sortable: true,
        sortKey: 'title',
        cell: (row) => row.title,
      },
      {
        id: 'gm',
        header: t('colGm'),
        cell: (row) => row.host_name,
        hideOnMobile: true,
      },
      {
        id: 'system',
        header: t('colSystem'),
        cell: (row) => row.game_system_name ?? '—',
        hideOnMobile: true,
      },
      {
        id: 'venue',
        header: t('colVenue'),
        cell: (row) => row.venue_path ?? '—',
        hideOnMobile: true,
      },
      {
        id: 'players',
        header: t('colPlayers'),
        cell: (row) => String(row.confirmed_count),
      },
      {
        id: 'paid',
        header: t('colPaid'),
        cell: (row) => `${row.paid_count}/${row.confirmed_count}`,
        hideOnMobile: true,
      },
      {
        id: 'actions',
        header: '',
        cell: (row) => (
          <Button
            size="sm"
            variant="ghost"
            onClick={(e) => {
              e.stopPropagation();
              setDetailId(row.id);
            }}
          >
            {t('viewDetails')}
          </Button>
        ),
        hideOnMobile: true,
      }
    );
    return cols;
  }, [isSuperAdmin, t]);

  return (
    <div className="space-y-6">
      <AdminPageHeader title={t('title')} description={t('description')} />

      <Card className="p-4 space-y-3">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Input
            placeholder={t('searchPlaceholder')}
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setSkip(0);
            }}
          />
          {showOrgPicker && (
            <Select
              value={orgFilter}
              onChange={(e) => {
                setOrgFilter(e.target.value);
                setSkip(0);
              }}
              options={orgOptions}
            />
          )}
          <Input
            type="date"
            value={dateFrom}
            onChange={(e) => {
              setDateFrom(e.target.value);
              setSkip(0);
            }}
            aria-label={t('dateFrom')}
          />
          <Input
            type="date"
            value={dateTo}
            onChange={(e) => {
              setDateTo(e.target.value);
              setSkip(0);
            }}
            aria-label={t('dateTo')}
          />
        </div>
        <Button variant="secondary" size="sm" onClick={() => load()}>
          {t('refresh')}
        </Button>
      </Card>

      {error && <p className="text-red-600 text-sm">{error}</p>}
      {loading && <p className="text-slate-600">{tc('loading')}</p>}

      <DataGrid
        rows={rows}
        columns={columns}
        rowKey={(r) => r.id}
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
        onRowClick={(row) => setDetailId(row.id)}
        emptyMessage={t('empty')}
        previousLabel={tc('previous')}
        nextLabel={tc('next')}
        pageSummary={(from, to, tot) => t('pageSummary', { from, to, total: tot })}
      />

      <SessionHistoryDetailModal
        nightTableId={detailId}
        isOpen={detailId !== null}
        onClose={() => setDetailId(null)}
      />
    </div>
  );
}