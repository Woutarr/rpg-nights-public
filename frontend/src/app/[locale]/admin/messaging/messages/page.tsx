'use client';

import { useEffect, useMemo, useState } from 'react';
import { useTranslations } from 'next-intl';
import { Link } from '@/i18n/routing';
import { useAdminOrgScope } from '@/hooks/useAdminOrgScope';
import { AdminPageHeader } from '@/components/admin/AdminPageHeader';
import { FilterBar, FilterField } from '@/components/admin/FilterBar';
import { OrgScopeEmptyState } from '@/components/admin/OrgScopeEmptyState';
import { Badge, Button, Card, Input, Select } from '@/components/ui';
import { downloadCsvRows } from '@/lib/csv';
import { filterRowsBySearch, sortRows } from '@/lib/clientList';
import { messagingApi, MessageSchedule } from '@/lib/api/endpoints/messaging';

const WEEKDAY_KEYS = [
  'weekdayMonday',
  'weekdayTuesday',
  'weekdayWednesday',
  'weekdayThursday',
  'weekdayFriday',
  'weekdaySaturday',
  'weekdaySunday',
] as const;

function formatScheduleSubtitle(
  item: MessageSchedule,
  t: ReturnType<typeof import('next-intl').useTranslations<'Messaging'>>
) {
  const time = item.local_send_time.slice(0, 5);
  if (item.schedule_kind === 'DAY_BEFORE') {
    return t('scheduleDayBefore', { time });
  }
  if (item.cadence === 'weekly' && item.send_weekday != null) {
    return t('scheduleWeekly', {
      weekday: t(WEEKDAY_KEYS[item.send_weekday] ?? 'weekdayMonday'),
      time,
    });
  }
  return t('scheduleDaily', { time });
}

export default function AdminMessagingMessagesPage() {
  const t = useTranslations('Messaging');
  const tNav = useTranslations('SuperAdmin');
  const { lockedOrgId, showOrgPicker } = useAdminOrgScope();
  const [messages, setMessages] = useState<MessageSchedule[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [sort, setSort] = useState('type');

  useEffect(() => {
    if (!lockedOrgId) return;
    setLoading(true);
    messagingApi.listMessages(lockedOrgId).then((res) => {
      if (res.data) setMessages(res.data);
      setLoading(false);
    });
  }, [lockedOrgId]);

  const visibleMessages = useMemo(() => {
    const filtered = filterRowsBySearch(messages, search, (item) => {
      const label = t(`types.${item.label_key}`);
      return `${label} ${item.message_type} ${item.schedule_kind}`;
    });
    return sortRows(filtered, sort, (item, key) => {
      if (key === 'enabled') return item.enabled ? 1 : 0;
      if (key === 'time') return item.local_send_time;
      return t(`types.${item.label_key}`);
    });
  }, [messages, search, sort, t]);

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
      <AdminPageHeader
        title={tNav('messagingMessagesNav')}
        description={t('messagesListDescription')}
        actions={
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={() =>
              downloadCsvRows(
                ['type', 'schedule', 'enabled', 'channels'],
                visibleMessages.map((item) => [
                  t(`types.${item.label_key}`),
                  formatScheduleSubtitle(item, t),
                  item.enabled,
                  (item.channels ?? []).join('; '),
                ]),
                'message-schedules.csv'
              )
            }
          >
            {t('downloadCsv')}
          </Button>
        }
      />
      <Card className="p-4">
        <FilterBar>
          <FilterField size="search">
            <Input
              label={t('messagesSearch')}
              placeholder={t('messagesSearchPlaceholder')}
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </FilterField>
          <FilterField size="select">
            <Select
              label={t('messagesSortLabel')}
              value={sort}
              onChange={(e) => setSort(e.target.value)}
              options={[
                { value: 'type', label: t('messagesSortType') },
                { value: '-type', label: t('messagesSortTypeDesc') },
                { value: 'time', label: t('messagesSortTime') },
                { value: '-enabled', label: t('messagesSortEnabled') },
              ]}
            />
          </FilterField>
        </FilterBar>
      </Card>
      {loading ? (
        <p className="text-sm text-slate-600 dark:text-slate-300">{t('loading')}</p>
      ) : (
        <ul className="space-y-3">
          {visibleMessages.map((item) => (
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
                        {formatScheduleSubtitle(item, t)}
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