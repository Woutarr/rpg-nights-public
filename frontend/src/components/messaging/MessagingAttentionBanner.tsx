'use client';

import { useCallback, useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { Link } from '@/i18n/routing';
import { messagingApi, MessagingAttentionItem } from '@/lib/api/endpoints/messaging';

export function MessagingAttentionBanner() {
  const t = useTranslations('Messaging.attention');
  const [items, setItems] = useState<MessagingAttentionItem[]>([]);

  const load = useCallback(async () => {
    const res = await messagingApi.listAttention();
    if (res.data) setItems(res.data);
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  if (!items.length) return null;

  return (
    <div className="rounded-md border border-amber-400 bg-amber-50 dark:bg-amber-950/40 p-3 space-y-2">
      <p className="font-medium text-amber-900 dark:text-amber-100">{t('title')}</p>
      <ul className="text-sm space-y-1">
        {items.map((item) => (
          <li key={`${item.organization_id}-${item.channel}`}>
            <Link href="/admin/messaging" className="underline">
              {item.attention_type === 'SETUP_REQUESTED'
                ? t('setupItem', { org: item.organization_name })
                : t('item', { org: item.organization_name, channel: item.channel })}
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}