'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import { useTranslations } from 'next-intl';
import { useRouter } from '@/i18n/routing';
import { auditApi, AuditLogEntry } from '@/lib/api/endpoints/audit';
import { DataGrid, type DataGridColumn } from '@/components/ui/DataGrid';
import { useAdminOrgScope } from '@/hooks/useAdminOrgScope';
import { AdminPageHeader } from '@/components/admin/AdminPageHeader';
import { formatDate, formatTime } from '@/lib/utils';

export default function PlatformActivityPage() {
  const t = useTranslations('SuperAdmin.platformActivity');
  const tc = useTranslations('Common');
  const { isSuperAdmin } = useAdminOrgScope();
  const router = useRouter();
  const [rows, setRows] = useState<AuditLogEntry[]>([]);
  const [total, setTotal] = useState(0);
  const [skip, setSkip] = useState(0);
  const [pageSize, setPageSize] = useState(50);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!isSuperAdmin) {
      router.replace('/admin');
    }
  }, [isSuperAdmin, router]);

  const load = useCallback(async () => {
    setLoading(true);
    const res = await auditApi.listPlatform(skip, pageSize);
    if (res.data) {
      setRows(res.data.items);
      setTotal(res.data.total);
    }
    setLoading(false);
  }, [skip, pageSize]);

  useEffect(() => {
    if (isSuperAdmin) {
      void load();
    }
  }, [isSuperAdmin, load]);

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
        cell: (row) => row.entity_type,
      },
    ];
  }, [t]);

  if (!isSuperAdmin) {
    return null;
  }

  return (
    <div className="space-y-6">
      <AdminPageHeader title={t('title')} description={t('description')} />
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
    </div>
  );
}