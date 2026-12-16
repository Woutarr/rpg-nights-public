'use client';

import { formatDate } from '@/lib/utils';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { useTranslations } from 'next-intl';
import { useRouter } from '@/i18n/routing';
import { useAuth } from '@/contexts/AuthContext';
import { Badge, Button, Card, ConfirmDialog, Input, Modal } from '@/components/ui';
import { downloadCsvRows } from '@/lib/csv';
import { filterRowsBySearch, sortRows } from '@/lib/clientList';
import {
  messagingAdminApi,
  MessagingOverviewRow,
} from '@/lib/api/endpoints/messaging_admin';
import { WhatsAppAdminTargetModal } from '@/components/messaging/WhatsAppAdminTargetModal';
import { OpenSeatDigestPanel } from '@/components/messaging/OpenSeatDigestPanel';
import { useActiveOrg } from '@/contexts/ActiveOrgContext';
import { AdminPageHeader } from '@/components/admin/AdminPageHeader';
import { FilterBar, FilterField } from '@/components/admin/FilterBar';

export default function MessagingOverviewPage() {
  const t = useTranslations('Messaging.adminOverview');
  const tc = useTranslations('Common');
  const { user } = useAuth();
  const router = useRouter();
  const { setActiveOrgBySlug } = useActiveOrg();
  const [rows, setRows] = useState<MessagingOverviewRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [previewOrgId, setPreviewOrgId] = useState<string | null>(null);
  const [targetOrg, setTargetOrg] = useState<MessagingOverviewRow | null>(null);
  const [confirmRevoke, setConfirmRevoke] = useState<string | null>(null);
  const [search, setSearch] = useState('');
  const [sort, setSort] = useState('organization_name');

  const toggleSort = (key: string) => {
    setSort((current) => {
      if (current === key) return `-${key}`;
      if (current === `-${key}`) return key;
      return key;
    });
  };

  const visibleRows = useMemo(() => {
    const filtered = filterRowsBySearch(
      rows,
      search,
      (row) =>
        `${row.organization_name} ${row.organization_slug} ${row.whatsapp_ui_status} ${row.discord_status}`
    );
    return sortRows(filtered, sort, (row, key) => {
      if (key === 'whatsapp_ui_status') return row.whatsapp_ui_status;
      if (key === 'last_digest') return row.last_digest_date ?? '';
      return row.organization_name;
    });
  }, [rows, search, sort]);

  const load = useCallback(async () => {
    setLoading(true);
    const res = await messagingAdminApi.overview();
    if (res.data) setRows(res.data);
    setLoading(false);
  }, []);

  useEffect(() => {
    if (user && user.global_role !== 'SUPER_ADMIN') {
      router.push('/admin');
      return;
    }
    void load();
  }, [user, router, load]);

  if (user?.global_role !== 'SUPER_ADMIN') return null;

  return (
    <div className="space-y-6 max-w-5xl">
      <AdminPageHeader
        title={t('title')}
        actions={
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={() =>
              downloadCsvRows(
                ['organization', 'slug', 'whatsapp', 'discord', 'last_digest'],
                visibleRows.map((row) => [
                  row.organization_name,
                  row.organization_slug,
                  row.whatsapp_ui_status,
                  row.discord_enabled ? row.discord_status : t('discordOff'),
                  row.last_digest_date
                    ? `${formatDate(row.last_digest_date)} (${row.last_digest_outcome})`
                    : '',
                ]),
                'messaging-overview.csv'
              )
            }
          >
            {t('downloadCsv')}
          </Button>
        }
      />
      <Card className="p-4 overflow-x-auto space-y-3">
        <FilterBar>
          <FilterField size="search">
            <Input
              label={t('search')}
              placeholder={t('searchPlaceholder')}
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </FilterField>
        </FilterBar>
        {loading ? (
          <p>{t('loading')}</p>
        ) : (
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left border-b">
                <th className="py-2">
                  <button type="button" className="hover:underline" onClick={() => toggleSort('organization_name')}>
                    {t('org')}
                  </button>
                </th>
                <th>
                  <button type="button" className="hover:underline" onClick={() => toggleSort('whatsapp_ui_status')}>
                    {t('whatsapp')}
                  </button>
                </th>
                <th>{t('discord')}</th>
                <th>
                  <button type="button" className="hover:underline" onClick={() => toggleSort('last_digest')}>
                    {t('lastDigest')}
                  </button>
                </th>
                <th>{t('actions')}</th>
              </tr>
            </thead>
            <tbody>
              {visibleRows.map((row) => (
                <tr key={row.organization_id} className="border-b align-top">
                  <td className="py-2">
                    <p className="font-medium">{row.organization_name}</p>
                    <p className="text-xs text-slate-500">{row.whatsapp_masked_phone || '—'}</p>
                  </td>
                  <td>
                    <Badge variant="secondary">{row.whatsapp_ui_status}</Badge>
                  </td>
                  <td>
                    <Badge variant="secondary">
                      {row.discord_enabled ? row.discord_status : t('discordOff')}
                    </Badge>
                  </td>
                  <td>
                    {row.last_digest_date
                      ? `${formatDate(row.last_digest_date)} (${row.last_digest_outcome})`
                      : '—'}
                  </td>
                  <td className="py-2">
                    <div className="flex flex-wrap items-center gap-2">
                    {row.whatsapp_ui_status === 'SETUP_REQUESTED' ? (
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() =>
                          void messagingAdminApi
                            .cancelSetup(row.organization_id)
                            .then(load)
                        }
                      >
                        {t('cancelRequest')}
                      </Button>
                    ) : null}
                    {['NOT_CONFIGURED', 'REVOKED'].includes(row.whatsapp_ui_status) ? (
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() =>
                          void messagingAdminApi
                            .requestSetup(row.organization_id)
                            .then(load)
                        }
                      >
                        {t('requestSetup')}
                      </Button>
                    ) : null}
                    <Button size="sm" variant="secondary" onClick={() => setTargetOrg(row)}>
                      {t('editTarget')}
                    </Button>
                    <Button size="sm" variant="secondary" onClick={() => setPreviewOrgId(row.organization_id)}>
                      {t('preview')}
                    </Button>
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() =>
                        void messagingAdminApi
                          .optOutOverride(row.organization_id)
                          .then(load)
                      }
                    >
                      {t('optOut')}
                    </Button>
                    <Button
                      size="sm"
                      variant="danger"
                      onClick={() => setConfirmRevoke(row.organization_id)}
                    >
                      {t('revoke')}
                    </Button>
                    <Button
                      size="sm"
                      onClick={() => {
                        setActiveOrgBySlug(row.organization_slug);
                        router.push('/admin/messaging/channels');
                      }}
                    >
                      {t('openOrg')}
                    </Button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>

      {targetOrg ? (
        <WhatsAppAdminTargetModal
          organizationId={targetOrg.organization_id}
          timezone={targetOrg.timezone}
          isOpen={Boolean(targetOrg)}
          onClose={() => setTargetOrg(null)}
          onSaved={() => void load()}
        />
      ) : null}

      <Modal
        isOpen={Boolean(previewOrgId)}
        onClose={() => setPreviewOrgId(null)}
        title={t('previewTitle')}
      >
        {previewOrgId ? (
          <OpenSeatDigestPanel organizationId={previewOrgId} allowCopy={false} />
        ) : null}
      </Modal>

      <ConfirmDialog
        isOpen={confirmRevoke !== null}
        onClose={() => setConfirmRevoke(null)}
        onConfirm={() => {
          if (!confirmRevoke) return;
          void messagingAdminApi.revoke(confirmRevoke).then(() => {
            setConfirmRevoke(null);
            void load();
          });
        }}
        title={t('confirmRevokeTitle')}
        message={t('confirmRevoke')}
        confirmLabel={t('confirmRevoke')}
        cancelLabel={tc('cancel')}
        variant="danger"
      />
    </div>
  );
}