'use client';

import { useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { Modal, Button, Badge } from '@/components/ui';
import { nightsApi, type NightHistoryDetail } from '@/lib/api/endpoints/nights';

function formatWhen(iso: string, timeZone?: string) {
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: 'medium',
    timeStyle: 'short',
    timeZone: timeZone || undefined,
  }).format(new Date(iso));
}

interface SessionHistoryDetailModalProps {
  nightTableId: string | null;
  isOpen: boolean;
  onClose: () => void;
}

export function SessionHistoryDetailModal({
  nightTableId,
  isOpen,
  onClose,
}: SessionHistoryDetailModalProps) {
  const t = useTranslations('SessionHistory');
  const tc = useTranslations('Common');
  const [detail, setDetail] = useState<NightHistoryDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen || !nightTableId) {
      setDetail(null);
      setError(null);
      return;
    }
    let cancelled = false;
    setLoading(true);
    setError(null);
    nightsApi.getHistoryDetail(nightTableId).then((res) => {
      if (cancelled) return;
      if (res.error) setError(res.error.message);
      else if (res.data) setDetail(res.data);
      setLoading(false);
    });
    return () => {
      cancelled = true;
    };
  }, [isOpen, nightTableId]);

  const showPaid =
    detail?.confirmed_players?.some((p) => p.paid !== null && p.paid !== undefined) ?? false;

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={detail?.title ?? t('detailTitle')}
      footer={
        <Button variant="ghost" onClick={onClose}>
          {t('close')}
        </Button>
      }
    >
      {loading && <p className="text-sm text-slate-600 dark:text-slate-300">{tc('loading')}</p>}
      {error && <p className="text-sm text-red-600">{error}</p>}
      {detail && !loading && (
        <div className="space-y-4 text-sm">
          <p className="text-slate-600 dark:text-slate-300">
            {detail.organization_name} ·{' '}
            {formatWhen(detail.occurrence_starts_at, detail.organization_timezone)}
            {detail.occurrence_ends_at &&
              ` – ${formatWhen(detail.occurrence_ends_at, detail.organization_timezone)}`}
          </p>
          {detail.game_system_name && (
            <p>
              <span className="font-medium">{t('gameSystem')}:</span> {detail.game_system_name}
            </p>
          )}
          {detail.venue_path && (
            <p>
              <span className="font-medium">{t('venue')}:</span> {detail.venue_path}
            </p>
          )}
          <p>
            <span className="font-medium">{t('gm')}:</span> {detail.host_name}
          </p>
          {detail.language && (
            <p>
              <span className="font-medium">{t('language')}:</span> {detail.language.toUpperCase()}
            </p>
          )}
          {detail.description && (
            <div
              className="prose prose-sm dark:prose-invert max-w-none"
              dangerouslySetInnerHTML={{ __html: detail.description }}
            />
          )}
          <div>
            <p className="font-medium mb-2">{t('players')}</p>
            {detail.confirmed_players.length === 0 ? (
              <p className="text-slate-500">{t('noPlayers')}</p>
            ) : (
              <ul className="space-y-1">
                {detail.confirmed_players.map((p) => (
                  <li key={p.user_id} className="flex items-center gap-2">
                    <span>{p.display_name}</span>
                    {showPaid && (
                      <Badge variant={p.paid ? 'success' : 'default'}>
                        {p.paid ? t('paid') : t('unpaid')}
                      </Badge>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}
    </Modal>
  );
}