'use client';

import { useLocale, useTranslations } from 'next-intl';
import { Badge, Button, Card } from '@/components/ui';
import type { MessageRun } from '@/lib/api/endpoints/messaging';
import { formatRunTime, outcomeVariant, runChannel } from './runFormat';

interface MessageRunDetailProps {
  run: MessageRun;
  timeZone: string;
  onClose: () => void;
}

export function MessageRunDetail({ run, timeZone, onClose }: MessageRunDetailProps) {
  const t = useTranslations('MessagingLog');
  const locale = useLocale();
  const parts = run.parts ?? [];

  return (
    <Card className="p-4 space-y-4" aria-label={t('detailTitle')}>
      <div className="flex items-start justify-between gap-2">
        <div className="space-y-1">
          <p className="font-semibold text-slate-900 dark:text-white">
            {t(`messageTypes.${run.message_type}`)}
          </p>
          <p className="text-sm text-slate-600 dark:text-slate-300">
            {formatRunTime(run.created_at, timeZone, locale)}
          </p>
          <div className="flex flex-wrap gap-1">
            <Badge variant="secondary">{t(`channels.${runChannel(run)}`)}</Badge>
            <Badge variant={outcomeVariant(run.outcome)}>{t(`outcomes.${run.outcome}`)}</Badge>
            {run.is_test ? <Badge variant="purple">{t('testBadge')}</Badge> : null}
          </div>
        </div>
        <Button type="button" variant="ghost" size="sm" onClick={onClose}>
          {t('close')}
        </Button>
      </div>

      <dl className="grid grid-cols-2 gap-2 text-sm">
        <dt className="text-slate-500">{t('partsLabel')}</dt>
        <dd>{t('partsSent', { sent: run.parts_sent, total: parts.length })}</dd>
        <dt className="text-slate-500">{t('attemptsLabel')}</dt>
        <dd>{run.attempts}</dd>
        {run.next_attempt_at ? (
          <>
            <dt className="text-slate-500">{t('nextAttemptLabel')}</dt>
            <dd>{formatRunTime(run.next_attempt_at, timeZone, locale)}</dd>
          </>
        ) : null}
      </dl>

      {run.error ? (
        <div className="rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-800 dark:border-red-900 dark:bg-red-950 dark:text-red-200">
          <p className="font-medium">{t('errorLabel')}</p>
          <p className="break-words">{run.error}</p>
        </div>
      ) : null}

      <div className="space-y-2">
        <p className="text-sm font-medium text-slate-700 dark:text-slate-200">{t('messageText')}</p>
        {parts.length === 0 ? (
          <p className="text-sm text-slate-500">{t('noMessageText')}</p>
        ) : (
          parts.map((part, index) => (
            <pre
              key={index}
              className="whitespace-pre-wrap break-words rounded-md bg-slate-100 p-3 text-xs text-slate-800 dark:bg-slate-800 dark:text-slate-100"
            >
              {part}
            </pre>
          ))
        )}
      </div>
    </Card>
  );
}
