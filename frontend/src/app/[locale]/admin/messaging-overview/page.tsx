'use client';

import { useCallback, useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { useRouter } from '@/i18n/routing';
import { useAuth } from '@/contexts/AuthContext';
import { Badge, Button, Card, Modal } from '@/components/ui';
import {
  messagingAdminApi,
  MessagingOverviewRow,
} from '@/lib/api/endpoints/messaging_admin';
import { WhatsAppAdminTargetModal } from '@/components/messaging/WhatsAppAdminTargetModal';
import { OpenSeatDigestPanel } from '@/components/messaging/OpenSeatDigestPanel';
import { useActiveOrg } from '@/contexts/ActiveOrgContext';
import { AdminPageHeader } from '@/components/admin/AdminPageHeader';

export default function MessagingOverviewPage() {
  const t = useTranslations('Messaging.adminOverview');
  const { user } = useAuth();
  const router = useRouter();
  const { setActiveOrgBySlug } = useActiveOrg();
  const [rows, setRows] = useState<MessagingOverviewRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [previewOrgId, setPreviewOrgId] = useState<string | null>(null);
  const [targetOrg, setTargetOrg] = useState<MessagingOverviewRow | null>(null);
  const [confirmRevoke, setConfirmRevoke] = useState<string | null>(null);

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
      <AdminPageHeader title={t('title')} />
      <Card className="p-4 overflow-x-auto">
        {loading ? (
          <p>{t('loading')}</p>
        ) : (
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left border-b">
                <th className="py-2">{t('org')}</th>
                <th>{t('whatsapp')}</th>
                <th>{t('discord')}</th>
                <th>{t('lastDigest')}</th>
                <th>{t('actions')}</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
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
                      ? `${row.last_digest_date} (${row.last_digest_outcome})`
                      : '—'}
                  </td>
                  <td className="py-2 space-x-1">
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
                        router.push('/admin/messaging');
                      }}
                    >
                      {t('openOrg')}
                    </Button>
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

      <Modal
        isOpen={Boolean(confirmRevoke)}
        onClose={() => setConfirmRevoke(null)}
        title={t('confirmRevokeTitle')}
      >
        <Button
          variant="danger"
          onClick={() => {
            if (!confirmRevoke) return;
            void messagingAdminApi.revoke(confirmRevoke).then(() => {
              setConfirmRevoke(null);
              void load();
            });
          }}
        >
          {t('confirmRevoke')}
        </Button>
      </Modal>
    </div>
  );
}