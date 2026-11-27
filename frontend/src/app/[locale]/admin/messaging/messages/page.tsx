'use client';

import { useTranslations } from 'next-intl';
import { useAdminOrgScope } from '@/hooks/useAdminOrgScope';
import { AdminPageHeader } from '@/components/admin/AdminPageHeader';
import { OrgScopeEmptyState } from '@/components/admin/OrgScopeEmptyState';
import { MessagingSettingsForm } from '@/components/messaging/MessagingSettingsForm';
import { OpenSeatDigestPanel } from '@/components/messaging/OpenSeatDigestPanel';

export default function AdminMessagingMessagesPage() {
  const t = useTranslations('Messaging');
  const tNav = useTranslations('SuperAdmin');
  const { lockedOrgId, showOrgPicker } = useAdminOrgScope();

  if (showOrgPicker || !lockedOrgId) {
    return (
      <div className="space-y-6">
        <AdminPageHeader title={tNav('messagingMessagesNav')} description={t('pageDescription')} />
        <OrgScopeEmptyState />
      </div>
    );
  }

  return (
    <div className="space-y-6 max-w-2xl">
      <AdminPageHeader title={tNav('messagingMessagesNav')} description={t('pageDescription')} />
      <MessagingSettingsForm organizationId={lockedOrgId} />
      <OpenSeatDigestPanel organizationId={lockedOrgId} />
    </div>
  );
}