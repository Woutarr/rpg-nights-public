'use client';

import { useCallback, useEffect, useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import { useAdminOrgScope } from '@/hooks/useAdminOrgScope';
import { AdminPageHeader } from '@/components/admin/AdminPageHeader';
import { FilterBar, FilterField } from '@/components/admin/FilterBar';
import { OrgScopeEmptyState } from '@/components/admin/OrgScopeEmptyState';
import { MessageRunDetail } from '@/components/admin/messaging/MessageRunDetail';
import {
  LOG_CHANNELS,
  LOG_MESSAGE_TYPES,
  LOG_OUTCOMES,
  formatRunTime,
  outcomeVariant,
  runChannel,
} from '@/components/admin/messaging/runFormat';
import { Badge, Button, Card, Select } from '@/components/ui';
import { messagingApi, MessageRun } from '@/lib/api/endpoints/messaging';

const PAGE_SIZE = 50;

export default function AdminMessagingLogPage() {
  const t = useTranslations('MessagingLog');
  const tNav = useTranslations('SuperAdmin');
  const locale = useLocale();
  const { lockedOrgId, showOrgPicker } = useAdminOrgScope();

  const [channel, setChannel] = useState('');
  const [outcome, setOutcome] = useState('');
  const [messageType, setMessageType] = useState('');
  const [runs, setRuns] = useState<MessageRun[]>([]);
  const [total, setTotal] = useState(0);
  const [timeZone, setTimeZone] = useState('UTC');
  const [loading, setLoading] = useState(true);
  const [loadFailed, setLoadFailed] = useState(false);
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const load = useCallback(
    async (offset: number) => {
      if (!lockedOrgId) return;
      setLoading(true);
      const res = await messagingApi.listRuns(lockedOrgId, {
        channel: channel || undefined,
        outcome: outcome || undefined,
        messageType: messageType || undefined,
        limit: PAGE_SIZE,
        offset,
      });
      setLoadFailed(!res.data);
      if (res.data) {
        const page = res.data;
        setRuns((prev) => (offset === 0 ? page.items : [...prev, ...page.items]));
        setTotal(page.total);
        setTimeZone(page.organization_timezone || 'UTC');
      }
      setLoading(false);
    },
    [lockedOrgId, channel, outcome, messageType]
  );

  useEffect(() => {
    setSelectedId(null);
    void load(0);
  }, [load]);

  const selected = runs.find((run) => run.id === selectedId) ?? null;

  if (showOrgPicker || !lockedOrgId) {
    return (
      <div className="space-y-6">
        <AdminPageHeader title={tNav('messagingLogNav')} description={t('description')} />
        <OrgScopeEmptyState />
      </div>
    );
  }

  const option = (prefix: string, values: readonly string[]) => [
    { value: '', label: t('filterAll') },
    ...values.map((value) => ({ value, label: t(`${prefix}.${value}`) })),
  ];

  return (
    <div className="space-y-6">
      <AdminPageHeader title={tNav('messagingLogNav')} description={t('description')} />
      <Card className="p-4">
        <FilterBar>
          <FilterField size="select">
            <Select
              id="log-filter-channel"
              label={t('filterChannel')}
              value={channel}
              onChange={(e) => setChannel(e.target.value)}
              options={option('channels', LOG_CHANNELS)}
            />
          </FilterField>
          <FilterField size="select">
            <Select
              id="log-filter-outcome"
              label={t('filterOutcome')}
              value={outcome}
              onChange={(e) => setOutcome(e.target.value)}
              options={option('outcomes', LOG_OUTCOMES)}
            />
          </FilterField>
          <FilterField size="select">
            <Select
              id="log-filter-message-type"
              label={t('filterMessageType')}
              value={messageType}
              onChange={(e) => setMessageType(e.target.value)}
              options={option('messageTypes', LOG_MESSAGE_TYPES)}
            />
          </FilterField>
        </FilterBar>
      </Card>

      <div className={selected ? 'grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,28rem)]' : ''}>
        <div className="space-y-3">
          {loadFailed ? (
            <Card className="p-6 text-center text-sm text-red-700 dark:text-red-300" role="alert">
              {t('loadError')}
            </Card>
          ) : null}
          {loadFailed && runs.length === 0 ? null : loading && runs.length === 0 ? (
            <p className="text-sm text-slate-600 dark:text-slate-300">{t('loading')}</p>
          ) : runs.length === 0 ? (
            <Card className="p-6 text-center text-sm text-slate-600 dark:text-slate-300">
              {t('empty')}
            </Card>
          ) : (
            <Card className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="text-left text-xs uppercase text-slate-500">
                  <tr>
                    <th className="px-3 py-2">{t('colTime')}</th>
                    <th className="px-3 py-2">{t('colChannel')}</th>
                    <th className="px-3 py-2">{t('colMessageType')}</th>
                    <th className="px-3 py-2">{t('colOutcome')}</th>
                    <th className="px-3 py-2">{t('colError')}</th>
                  </tr>
                </thead>
                <tbody>
                  {runs.map((run) => (
                    <tr
                      key={run.id}
                      onClick={() => setSelectedId(run.id)}
                      className={`cursor-pointer border-t border-slate-100 hover:bg-slate-50 dark:border-slate-800 dark:hover:bg-slate-800/50 ${
                        run.id === selectedId ? 'bg-slate-50 dark:bg-slate-800/50' : ''
                      }`}
                    >
                      <td className="px-3 py-2 whitespace-nowrap">
                        {formatRunTime(run.created_at, timeZone, locale)}
                      </td>
                      <td className="px-3 py-2">
                        <span className="flex flex-wrap gap-1">
                          <Badge variant="secondary">{t(`channels.${runChannel(run)}`)}</Badge>
                          {run.is_test ? <Badge variant="purple">{t('testBadge')}</Badge> : null}
                        </span>
                      </td>
                      <td className="px-3 py-2">{t(`messageTypes.${run.message_type}`)}</td>
                      <td className="px-3 py-2">
                        <Badge variant={outcomeVariant(run.outcome)}>{t(`outcomes.${run.outcome}`)}</Badge>
                      </td>
                      <td className="px-3 py-2 max-w-xs truncate text-slate-600 dark:text-slate-300">
                        {run.error ?? ''}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Card>
          )}
          {runs.length < total ? (
            <Button
              type="button"
              variant="secondary"
              size="sm"
              disabled={loading}
              onClick={() => void load(runs.length)}
            >
              {t('loadMore', { shown: runs.length, total })}
            </Button>
          ) : null}
        </div>
        {selected ? (
          <MessageRunDetail run={selected} timeZone={timeZone} onClose={() => setSelectedId(null)} />
        ) : null}
      </div>
    </div>
  );
}
