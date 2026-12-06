'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import { useTranslations } from 'next-intl';
import { useRouter } from '@/i18n/routing';
import { emailLogApi, EmailLogEntry } from '@/lib/api/endpoints/emailLog';
import { Button, Card, Input, Badge } from '@/components/ui';
import { DataGrid, type DataGridColumn } from '@/components/ui/DataGrid';
import { useAdminOrgScope } from '@/hooks/useAdminOrgScope';
import { AdminPageHeader } from '@/components/admin/AdminPageHeader';
import { FilterBar, FilterField } from '@/components/admin/FilterBar';
import { formatDate, formatTime } from '@/lib/utils';

function toUtcIso(dateStr: string, endOfDay: boolean) {
  const suffix = endOfDay ? 'T23:59:59.999Z' : 'T00:00:00.000Z';
  return new Date(`${dateStr}${suffix}`).toISOString();
}

export default function AdminEmailLogPage() {
  const t = useTranslations('SuperAdmin.emailLog');
  const tc = useTranslations('Common');
  const { isSuperAdmin } = useAdminOrgScope();
  const router = useRouter();
  const [rows, setRows] = useState<EmailLogEntry[]>([]);
  const [total, setTotal] = useState(0);
  const [skip, setSkip] = useState(0);
  const [pageSize, setPageSize] = useState(50);
  const [loading, setLoading] = useState(true);
  const [downloading, setDownloading] = useState(false);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [sort, setSort] = useState('-created_at');

  useEffect(() => {
    setSkip(0);
  }, [search, statusFilter, dateFrom, dateTo, sort]);

  useEffect(() => {
    if (!isSuperAdmin) {
      router.replace('/admin');
    }
  }, [isSuperAdmin, router]);

  const listParams = useMemo(
    () => ({
      q: search.trim() || undefined,
      status: statusFilter || undefined,
      date_from: dateFrom ? toUtcIso(dateFrom, false) : undefined,
      date_to: dateTo ? toUtcIso(dateTo, true) : undefined,
      sort,
      skip,
      limit: pageSize,
    }),
    [search, statusFilter, dateFrom, dateTo, sort, skip, pageSize]
  );

  const load = useCallback(async () => {
    setLoading(true);
    const res = await emailLogApi.list(listParams);
    if (res.data) {
      setRows(res.data.items);
      setTotal(res.data.total);
    }
    setLoading(false);
  }, [listParams]);

  useEffect(() => {
    if (isSuperAdmin) {
      void load();
    }
  }, [isSuperAdmin, load]);

  const columns = useMemo((): DataGridColumn<EmailLogEntry>[] => {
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
        id: 'to',
        header: t('colTo'),
        sortable: true,
        sortKey: 'to_email',
        cell: (row) => (
          <span>
            {row.to_name ? `${row.to_name} <${row.to_email}>` : row.to_email}
          </span>
        ),
      },
      {
        id: 'subject',
        header: t('colSubject'),
        sortable: true,
        sortKey: 'subject',
        cell: (row) => row.subject,
      },
      {
        id: 'status',
        header: t('colStatus'),
        sortable: true,
        sortKey: 'status',
        cell: (row) => (
          <Badge size="sm" variant={row.status === 'accepted' ? 'success' : 'warning'}>
            {row.status === 'accepted' ? t('statusAccepted') : t('statusFailed')}
          </Badge>
        ),
      },
      {
        id: 'backend',
        header: t('colBackend'),
        sortable: true,
        sortKey: 'backend',
        cell: (row) => row.backend,
      },
      {
        id: 'error',
        header: t('colError'),
        cell: (row) => row.error_message ?? '—',
      },
    ];
  }, [t]);

  const downloadCsv = async () => {
    setDownloading(true);
    try {
      const { skip: _s, limit: _l, ...rest } = listParams;
      await emailLogApi.download(rest);
    } finally {
      setDownloading(false);
    }
  };

  if (!isSuperAdmin) {
    return null;
  }

  return (
    <div className="space-y-6">
      <AdminPageHeader
        title={t('title')}
        description={t('description')}
        actions={
          <Button
            type="button"
            variant="secondary"
            size="sm"
            disabled={downloading}
            onClick={() => void downloadCsv()}
          >
            {t('downloadCsv')}
          </Button>
        }
      />
      <Card className="p-4">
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
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder={t('searchPlaceholder')}
            />
          </FilterField>
          <FilterField size="short">
            <Input
              label={t('filterStatus')}
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              placeholder={t('filterAll')}
              list="email-log-status-options"
            />
          </FilterField>
        </FilterBar>
        <datalist id="email-log-status-options">
          <option value="accepted" />
          <option value="failed" />
        </datalist>
      </Card>
      {loading && (
        <p className="text-slate-600 text-sm" style={{ color: 'var(--color-text-secondary)' }}>
          {tc('loading')}
        </p>
      )}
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
    </div>
  );
}