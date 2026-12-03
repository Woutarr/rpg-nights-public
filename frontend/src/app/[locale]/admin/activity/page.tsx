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
  const { isSuperAdmin, lockedOrgId, isAllOrganizations } = useAdminOrgScope();
  const router = useRouter();
  const [rows, setRows] = useState<AuditLogEntry[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);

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
    const res = await auditApi.listForOrganization(lockedOrgId);
    if (res.data) {
      setRows(res.data.items);
      setTotal(res.data.total);
    }
    setLoading(false);
  }, [lockedOrgId]);

  useEffect(() => {
    load();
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
        <DataGrid
          columns={columns}
          rows={rows}
          rowKey={(row) => row.id}
          loading={loading}
          totalCount={total}
          emptyMessage={t('empty')}
        />
      )}
    </div>
  );
}