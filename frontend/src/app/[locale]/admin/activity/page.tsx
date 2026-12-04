'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import { useTranslations } from 'next-intl';
import { auditApi, AuditLogEntry } from '@/lib/api/endpoints/audit';
import { Button, Card, Input } from '@/components/ui';
import { DataGrid, type DataGridColumn } from '@/components/ui/DataGrid';
import { useAdminOrgScope } from '@/hooks/useAdminOrgScope';
import { AdminPageHeader } from '@/components/admin/AdminPageHeader';
import { FilterBar, FilterField } from '@/components/admin/FilterBar';
import { formatDate, formatTime } from '@/lib/utils';
import { useRouter } from '@/i18n/routing';

function toUtcIso(dateStr: string, endOfDay: boolean) {
  const suffix = endOfDay ? 'T23:59:59.999Z' : 'T00:00:00.000Z';
  return new Date(`${dateStr}${suffix}`).toISOString();
}

export default function AdminActivityPage() {
  const t = useTranslations('SuperAdmin.activity');
  const tc = useTranslations('Common');
  const { isSuperAdmin, lockedOrgId, isAllOrganizations } = useAdminOrgScope();
  const router = useRouter();
  const [rows, setRows] = useState<AuditLogEntry[]>([]);
  const [total, setTotal] = useState(0);
  const [skip, setSkip] = useState(0);
  const [pageSize, setPageSize] = useState(50);
  const [loading, setLoading] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [search, setSearch] = useState('');
  const [actionFilter, setActionFilter] = useState('');
  const [entityFilter, setEntityFilter] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [sort, setSort] = useState('-created_at');

  useEffect(() => {
    setSkip(0);
  }, [lockedOrgId, search, actionFilter, entityFilter, dateFrom, dateTo, sort]);

  useEffect(() => {
    if (!isSuperAdmin) {
      router.replace('/admin');
    }
  }, [isSuperAdmin, router]);

  const listParams = useMemo(
    () => ({
      q: search.trim() || undefined,
      action: actionFilter || undefined,
      entity_type: entityFilter || undefined,
      date_from: dateFrom ? toUtcIso(dateFrom, false) : undefined,
      date_to: dateTo ? toUtcIso(dateTo, true) : undefined,
      sort,
      skip,
      limit: pageSize,
    }),
    [search, actionFilter, entityFilter, dateFrom, dateTo, sort, skip, pageSize]
  );

  const load = useCallback(async () => {
    if (!lockedOrgId) {
      setRows([]);
      setTotal(0);
      return;
    }
    setLoading(true);
    const res = await auditApi.listForOrganization(lockedOrgId, listParams);
    if (res.data) {
      setRows(res.data.items);
      setTotal(res.data.total);
    }
    setLoading(false);
  }, [lockedOrgId, listParams]);

  useEffect(() => {
    void load();
  }, [load]);

  const columns = useMemo((): DataGridColumn<AuditLogEntry>[] => {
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
        header: t('colAction'),
        sortable: true,
        sortKey: 'action',
        cell: (row) => row.action,
      },
      {
        id: 'entity',
        header: t('colEntity'),
        sortable: true,
        sortKey: 'entity_type',
        cell: (row) => `${row.entity_type}`,
      },
    ];
  }, [t]);

  const downloadCsv = async () => {
    if (!lockedOrgId) return;
    setDownloading(true);
    try {
      const { skip: _s, limit: _l, ...rest } = listParams;
      await auditApi.downloadForOrganization(lockedOrgId, rest);
    } finally {
      setDownloading(false);
    }
  };

  return (
    <div className="space-y-6">
      <AdminPageHeader
        title={t('title')}
        description={t('description')}
        actions={
          lockedOrgId ? (
            <Button
              type="button"
              variant="secondary"
              size="sm"
              disabled={downloading}
              onClick={() => void downloadCsv()}
            >
              {t('downloadCsv')}
            </Button>
          ) : null
        }
      />

      {isAllOrganizations || !lockedOrgId ? (
        <Card>
          <Card.Content
            className="py-8 text-center text-sm"
            style={{ color: 'var(--color-text-secondary)' }}
          >
            {t('selectOrgHint')}
          </Card.Content>
        </Card>
      ) : (
        <>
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
                  label={t('filterAction')}
                  value={actionFilter}
                  onChange={(e) => setActionFilter(e.target.value)}
                  placeholder={t('filterAll')}
                />
              </FilterField>
              <FilterField size="short">
                <Input
                  label={t('filterEntityType')}
                  value={entityFilter}
                  onChange={(e) => setEntityFilter(e.target.value)}
                  placeholder={t('filterAll')}
                />
              </FilterField>
            </FilterBar>
          </Card>
          {loading ? (
            <p className="text-sm" style={{ color: 'var(--color-text-secondary)' }}>
              {tc('loading')}
            </p>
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