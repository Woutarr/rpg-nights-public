'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import { useTranslations } from 'next-intl';
import { auditApi, AuditLogEntry } from '@/lib/api/endpoints/audit';
import { Card } from '@/components/ui';
import { DataGrid, type DataGridColumn } from '@/components/ui/DataGrid';
import { useAdminOrgScope } from '@/hooks/useAdminOrgScope';
import { AdminPageHeader } from '@/components/admin/AdminPageHeader';
import { formatDate, formatTime } from '@/lib/utils';
import { useRouter } from '@/i18n/routing';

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

  useEffect(() => {
    setSkip(0);
  }, [lockedOrgId]);

  useEffect(() => {
    if (!isSuperAdmin) {
      router.replace('/admin');
    }
  }, [isSuperAdmin, router]);

  const load = useCallback(async () => {
    if (!lockedOrgId) {
      setRows([]);
      setTotal(0);
      return;
    }
    setLoading(true);
    const res = await auditApi.listForOrganization(lockedOrgId, skip, pageSize);
    if (res.data) {
      setRows(res.data.items);
      setTotal(res.data.total);
    }
    setLoading(false);
  }, [lockedOrgId, skip, pageSize]);

  useEffect(() => {
    void load();
  }, [load]);

  const columns = useMemo((): DataGridColumn<AuditLogEntry>[] => {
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
        id: 'action',
        header: t('colAction'),
        cell: (row) => row.action,
      },
      {
        id: 'entity',
        header: t('colEntity'),
        cell: (row) => `${row.entity_type}`,
      },
    ];
  }, [t]);

  return (
  <div className="space-y-6">
      <AdminPageHeader title={t('title')} description={t('description')} />

      {isAllOrganizations || !lockedOrgId ? (
        <Card>
          <Card.Content className="py-8 text-center text-sm" style={{ color: 'var(--color-text-secondary)' }}>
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