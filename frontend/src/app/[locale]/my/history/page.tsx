'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import { useTranslations } from 'next-intl';
import { useAuth } from '@/contexts/AuthContext';
import { useRouter } from '@/i18n/routing';
import { Button, Card } from '@/components/ui';
import { nightsApi, type NightHistoryItem } from '@/lib/api/endpoints/nights';
import { SessionHistoryDetailModal } from '@/components/nights/SessionHistoryDetailModal';

const PAGE_SIZE = 20;

function formatWhen(iso: string, timeZone?: string) {
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: 'medium',
    timeStyle: 'short',
    timeZone: timeZone || undefined,
  }).format(new Date(iso));
}

type Tab = 'played' | 'hosted';

export default function MyHistoryPage() {
  const t = useTranslations('MyHistory');
  const tCommon = useTranslations('Common');
  const { isLoading: authLoading, isAuthenticated, user, orgMemberships } = useAuth();
  const router = useRouter();
  const [tab, setTab] = useState<Tab>('played');
  const [items, setItems] = useState<NightHistoryItem[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [detailId, setDetailId] = useState<string | null>(null);

  const canHostTab = useMemo(() => {
    if (user?.global_role === 'SUPER_ADMIN') return true;
    return orgMemberships.some((m) => m.role === 'GM' || m.role === 'ADMIN');
  }, [user, orgMemberships]);

  const load = useCallback(
    async (reset: boolean) => {
      setLoading(true);
      const skip = reset ? 0 : items.length;
      const fetcher = tab === 'played' ? nightsApi.listPlayedHistory : nightsApi.listHostedHistory;
      const res = await fetcher({ skip: reset ? 0 : skip, limit: PAGE_SIZE });
      if (res.data) {
        setTotal(res.data.total);
        setItems((prev) => (reset ? res.data!.items : [...prev, ...res.data!.items]));
      }
      setLoading(false);
    },
    [tab, items.length]
  );

  useEffect(() => {
    if (!authLoading && !isAuthenticated) {
      router.push('/auth/login');
    }
  }, [authLoading, isAuthenticated, router]);

  useEffect(() => {
    if (isAuthenticated) {
      setItems([]);
      load(true);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isAuthenticated, tab]);

  if (!isAuthenticated) return null;

  const hasMore = items.length < total;

  return (
    <div className="max-w-3xl mx-auto mt-8 px-4 space-y-4">
      <h1 className="text-2xl font-semibold text-slate-900 dark:text-white">{t('title')}</h1>

      <div className="flex gap-2 border-b border-slate-200 dark:border-slate-700">
        <button
          type="button"
          className={`px-4 py-2 text-sm font-medium border-b-2 -mb-px ${
            tab === 'played'
              ? 'border-[var(--color-primary)] text-[var(--color-primary)]'
              : 'border-transparent text-slate-600'
          }`}
          onClick={() => setTab('played')}
        >
          {t('tabPlayed')}
        </button>
        {canHostTab && (
          <button
            type="button"
            className={`px-4 py-2 text-sm font-medium border-b-2 -mb-px ${
              tab === 'hosted'
                ? 'border-[var(--color-primary)] text-[var(--color-primary)]'
                : 'border-transparent text-slate-600'
            }`}
            onClick={() => setTab('hosted')}
          >
            {t('tabHosted')}
          </button>
        )}
      </div>

      {loading && items.length === 0 ? (
        <p className="text-slate-600 dark:text-slate-300">{tCommon('loading')}</p>
      ) : items.length === 0 ? (
        <Card className="p-6 text-slate-600 dark:text-slate-300">{t('empty')}</Card>
      ) : (
        <>
          <ul className="space-y-3">
            {items.map((row) => (
              <li key={row.id}>
                <Card className="p-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
                  <div>
                    <p className="font-medium text-slate-900 dark:text-white">{row.title}</p>
                    <p className="text-sm text-slate-600 dark:text-slate-300">
                      {row.organization_name} ·{' '}
                      {formatWhen(row.occurrence_starts_at, row.organization_timezone)}
                    </p>
                    {row.game_system_name && (
                      <p className="text-sm text-slate-500">{row.game_system_name}</p>
                    )}
                  </div>
                  <Button variant="ghost" size="sm" onClick={() => setDetailId(row.id)}>
                    {t('details')}
                  </Button>
                </Card>
              </li>
            ))}
          </ul>
          {hasMore && (
            <div className="flex justify-center">
              <Button variant="secondary" disabled={loading} onClick={() => load(false)}>
                {loading ? tCommon('loading') : t('loadMore')}
              </Button>
            </div>
          )}
        </>
      )}

      <SessionHistoryDetailModal
        nightTableId={detailId}
        isOpen={detailId !== null}
        onClose={() => setDetailId(null)}
      />
    </div>
  );
}