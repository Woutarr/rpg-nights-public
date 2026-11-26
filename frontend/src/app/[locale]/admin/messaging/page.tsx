'use client';

import { useTranslations } from 'next-intl';
import { useAdminOrgScope } from '@/hooks/useAdminOrgScope';
import { MessagingSettingsForm } from '@/components/messaging/MessagingSettingsForm';
import { OpenSeatDigestPanel } from '@/components/messaging/OpenSeatDigestPanel';
import { DiscordIntegrationCard } from '@/components/messaging/DiscordIntegrationCard';

export default function AdminMessagingPage() {
  const t = useTranslations('Messaging');
  const { lockedOrgId, showOrgPicker } = useAdminOrgScope();

  if (showOrgPicker || !lockedOrgId) {
    return (
      <p className="text-sm text-slate-600 dark:text-slate-300">{t('selectOrgHint')}</p>
    );
  }

  return (
    <div className="space-y-6 max-w-2xl">
      <p className="text-sm text-slate-600 dark:text-slate-300">{t('pageDescription')}</p>
      <MessagingSettingsForm organizationId={lockedOrgId} />
      <DiscordIntegrationCard organizationId={lockedOrgId} />
      <OpenSeatDigestPanel organizationId={lockedOrgId} />
    </div>
  );
}