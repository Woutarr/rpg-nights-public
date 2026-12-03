'use client';

import { useTranslations } from 'next-intl';
import { useAdminOrgScope } from '@/hooks/useAdminOrgScope';
import { AdminPageHeader } from '@/components/admin/AdminPageHeader';
import { OrgScopeEmptyState } from '@/components/admin/OrgScopeEmptyState';
import { DiscordIntegrationCard } from '@/components/messaging/DiscordIntegrationCard';
import { TelegramIntegrationCard } from '@/components/messaging/TelegramIntegrationCard';
import { WhatsAppIntegrationCard } from '@/components/messaging/WhatsAppIntegrationCard';
import { MessagingAttentionBanner } from '@/components/messaging/MessagingAttentionBanner';
import { organizationsApi } from '@/lib/api/endpoints/organizations';
import { useEffect, useState } from 'react';

export default function AdminMessagingChannelsPage() {
  const t = useTranslations('Messaging');
  const tNav = useTranslations('SuperAdmin');
  const { lockedOrgId, showOrgPicker } = useAdminOrgScope();
  const [timezone, setTimezone] = useState<string | null>(null);

  useEffect(() => {
    if (!lockedOrgId) {
      setTimezone(null);
      return;
    }
    organizationsApi.listAdmin().then((res) => {
      const org = res.data?.find((o) => o.id === lockedOrgId);
      setTimezone(org?.timezone ?? null);
    });
  }, [lockedOrgId]);

  if (showOrgPicker || !lockedOrgId) {
    return (
      <div className="space-y-6">
        <AdminPageHeader title={tNav('messagingChannelsNav')} description={t('channelsPageDescription')} />
        <OrgScopeEmptyState />
      </div>
    );
  }

  return (
    <div className="space-y-6 max-w-2xl">
      <AdminPageHeader title={tNav('messagingChannelsNav')} description={t('channelsPageDescription')} />
      <MessagingAttentionBanner />
      {timezone ? (
        <p className="text-sm text-slate-600 dark:text-slate-300">
          {t('timezoneLabel', { timezone })}
        </p>
      ) : null}
      <DiscordIntegrationCard organizationId={lockedOrgId} />
      <TelegramIntegrationCard organizationId={lockedOrgId} />
      <WhatsAppIntegrationCard organizationId={lockedOrgId} />
    </div>
  );
}