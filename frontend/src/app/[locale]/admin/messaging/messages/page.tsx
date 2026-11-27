'use client';

import { useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { Link } from '@/i18n/routing';
import { useAdminOrgScope } from '@/hooks/useAdminOrgScope';
import { AdminPageHeader } from '@/components/admin/AdminPageHeader';
import { OrgScopeEmptyState } from '@/components/admin/OrgScopeEmptyState';
import { Badge, Card } from '@/components/ui';
import { messagingApi, MessageSchedule } from '@/lib/api/endpoints/messaging';

export default function AdminMessagingMessagesPage() {
  const t = useTranslations('Messaging');
  const tNav = useTranslations('SuperAdmin');
  const { lockedOrgId, showOrgPicker } = useAdminOrgScope();
  const [messages, setMessages] = useState<MessageSchedule[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!lockedOrgId) return;
    setLoading(true);
    messagingApi.listMessages(lockedOrgId).then((res) => {
      if (res.data) setMessages(res.data);
      setLoading(false);
    });
  }, [lockedOrgId]);

  if (showOrgPicker || !lockedOrgId) {
    return (
      <div className="space-y-6">
        <AdminPageHeader title={tNav('messagingMessagesNav')} description={t('messagesListDescription')} />
        <OrgScopeEmptyState />
      </div>
    );
  }

  return (
    <div className="space-y-6 max-w-3xl">
      <AdminPageHeader title={tNav('messagingMessagesNav')} description={t('messagesListDescription')} />
      {loading ? (
        <p className="text-sm text-slate-600 dark:text-slate-300">{t('loading')}</p>
      ) : (
        <ul className="space-y-3">
          {messages.map((item) => (
            <li key={item.message_type}>
              <Link href={`/admin/messaging/messages/${item.message_type}`}>
                <Card className="p-4 hover:opacity-90 transition-opacity">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <p className="font-semibold text-slate-900 dark:text-white">
                        {t(`types.${item.label_key}`)}
                      </p>
                      <p className="text-sm text-slate-600 dark:text-slate-300">
                        {t(`types.${item.description_key}`)}
                      </p>
                      <p className="text-xs text-slate-500 mt-2">
                        {t('sendTimeShort', { time: item.local_send_time.slice(0, 5) })}
                      </p>
                    </div>
                    <div className="flex flex-wrap gap-1">
                      {item.channels.map((ch) => (
                        <Badge key={ch} variant="secondary">
                          {ch}
                        </Badge>
                      ))}
                      <Badge variant={item.enabled ? 'success' : 'outline'}>
                        {item.enabled ? t('enabled') : t('disabled')}
                      </Badge>
                    </div>
                  </div>
                </Card>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}