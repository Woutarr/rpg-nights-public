'use client';

import { useParams } from 'next/navigation';
import { useTranslations } from 'next-intl';
import { Link } from '@/i18n/routing';
import { useAdminOrgScope } from '@/hooks/useAdminOrgScope';
import { AdminPageHeader } from '@/components/admin/AdminPageHeader';
import { OrgScopeEmptyState } from '@/components/admin/OrgScopeEmptyState';
import { MessageScheduleForm } from '@/components/messaging/MessageScheduleForm';
import { OpenSeatDigestPanel } from '@/components/messaging/OpenSeatDigestPanel';
import { Button } from '@/components/ui';

function messageTypeToLabelKey(messageType: string): string {
  const map: Record<string, string> = {
    OPEN_SEAT_DIGEST: 'openSeatDigest',
    NEW_TABLES: 'newTables',
    CANCELLATIONS: 'cancellations',
    AVAILABLE_SESSIONS: 'availableSessions',
    DAY_BEFORE_REMINDER: 'dayBeforeReminder',
  };
  return map[messageType] ?? 'openSeatDigest';
}

export default function AdminMessagingMessageDetailPage() {
  const t = useTranslations('Messaging');
  const tNav = useTranslations('SuperAdmin');
  const params = useParams();
  const messageType = String(params.type);
  const { lockedOrgId, showOrgPicker } = useAdminOrgScope();

  if (showOrgPicker || !lockedOrgId) {
    return (
      <div className="space-y-6">
        <AdminPageHeader title={tNav('messagingMessagesNav')} />
        <OrgScopeEmptyState />
      </div>
    );
  }

  return (
    <div className="space-y-6 max-w-2xl">
      <AdminPageHeader
        title={t(`types.${messageTypeToLabelKey(messageType)}`)}
        actions={
          <Link href="/admin/messaging/messages">
            <Button variant="secondary" size="sm">
              {t('backToMessages')}
            </Button>
          </Link>
        }
      />
      <MessageScheduleForm organizationId={lockedOrgId} messageType={messageType} />
      <OpenSeatDigestPanel organizationId={lockedOrgId} messageType={messageType} />
    </div>
  );
}