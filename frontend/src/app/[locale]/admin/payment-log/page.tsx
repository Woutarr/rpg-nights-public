'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import { useTranslations } from 'next-intl';
import { nightsApi, PaymentLogEntry } from '@/lib/api/endpoints/nights';
import { Button, Card, Badge } from '@/components/ui';
import { DataGrid, type DataGridColumn } from '@/components/ui/DataGrid';
import { useAdminOrgScope } from '@/hooks/useAdminOrgScope';
import { AdminPageHeader } from '@/components/admin/AdminPageHeader';
import { formatDate, formatTime } from '@/lib/utils';

export default function AdminPaymentLogPage() {
  const t = useTranslations('SuperAdmin.paymentLog');
  const tc = useTranslations('Common');
  const { lockedOrgId, isAllOrganizations } = useAdminOrgScope();
  const [rows, setRows] = useState<PaymentLogEntry[]>([]);
  const [total, setTotal] = useState(0);
  const [skip, setSkip] = useState(0);
  const [pageSize, setPageSize] = useState(50);
  const [loading, setLoading] = useState(false);
  const [downloading, setDownloading] = useState(false);

  useEffect(() => {
    setSkip(0);
  }, [lockedOrgId]);

  const load = useCallback(async () => {
    if (!lockedOrgId) {
      setRows([]);
      setTotal(0);
      return;
    }
    setLoading(true);
    const res = await nightsApi.listAdminPaymentLog(lockedOrgId, { skip, limit: pageSize });
    if (res.data) {
      setRows(res.data.items);
      setTotal(res.data.total);
    }
    setLoading(false);
  }, [lockedOrgId, skip, pageSize]);

  useEffect(() => {
    void load();
  }, [load]);

  const columns = useMemo((): DataGridColumn<PaymentLogEntry>[] => {
    return [
      {
        id: 'when',
        header: t('colWhen'),
        cell: (row) => (
          <span>
            {formatDate(row.created_at)} {formatTime(row.created_at)}
          </span>
        ),
      },
      {
        id: 'acceptedBy',
        header: t('colAcceptedBy'),
        cell: (row) => row.accepted_by_name,
      },
      {
        id: 'email',
        header: t('colEmail'),
        cell: (row) => row.accepted_by_email,
      },
      {
        id: 'table',
        header: t('colTable'),
        cell: (row) => row.table_title,
      },
      {
        id: 'player',
        header: t('colPlayer'),
        cell: (row) => row.player_name,
      },
      {
        id: 'paid',
        header: t('colPaid'),
        cell: (row) => (
          <Badge size="sm" variant={row.paid ? 'success' : 'default'}>
            {row.paid ? '✓' : '—'}
          </Badge>
        ),
      },
    ];
  }, [t]);

  const downloadCsv = async () => {
    if (!lockedOrgId) return;
    setDownloading(true);
    try {
      await nightsApi.downloadAdminPaymentLogCsv(lockedOrgId);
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
              size="sm"
              variant="secondary"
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
          {loading && (
            <p className="text-slate-600 text-sm" style={{ color: 'var(--color-text-secondary)' }}>
              {tc('loading')}
            </p>
          )}
          <DataGrid
            columns={columns}
            rows={rows}
            rowKey={(row) => row.id}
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