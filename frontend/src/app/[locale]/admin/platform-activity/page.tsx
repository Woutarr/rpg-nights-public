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
  const { isSuperAdmin } = useAdminOrgScope();
  const router = useRouter();
  const [rows, setRows] = useState<AuditLogEntry[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!isSuperAdmin) {
      router.replace('/admin');
    }
  }, [isSuperAdmin, router]);

  const load = useCallback(async () => {
    setLoading(true);
    const res = await auditApi.listPlatform();
    if (res.data) {
      setRows(res.data.items);
    }
    setLoading(false);
  }, []);

  useEffect(() => {
    if (isSuperAdmin) {
      load();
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
      <DataGrid
        columns={columns}
        rows={rows}
        rowKey={(row) => row.id}
        loading={loading}
        totalCount={rows.length}
        emptyMessage={t('empty')}
      />
    </div>
  );
}