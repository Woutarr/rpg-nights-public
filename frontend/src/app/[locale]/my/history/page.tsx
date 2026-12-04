'use client';

import { useCallback, useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { useAuth } from '@/contexts/AuthContext';
import { isSuperAdmin } from '@/lib/auth/roles';
import { useActiveOrg } from '@/contexts/ActiveOrgContext';
import { scopedPath } from '@/lib/orgPaths';
import { Link, useRouter } from '@/i18n/routing';
import { Button, Card, ConfirmDialog } from '@/components/ui';
import {
  nightsApi,
  type MyNightBooking,
  type NightHistoryItem,
} from '@/lib/api/endpoints/nights';
import { SessionHistoryDetail } from '@/components/nights/SessionHistoryDetail';
import { cn } from '@/lib/utils';

const PAGE_SIZE = 20;

function formatWhen(iso: string, timeZone?: string) {
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: 'medium',
    timeStyle: 'short',
    timeZone: timeZone || undefined,
  }).format(new Date(iso));
}

type Tab = 'upcoming' | 'played' | 'hosted';

export default function MyHistoryPage() {
  const t = useTranslations('MyHistory');
  const tCommon = useTranslations('Common');
  const { isLoading: authLoading, isAuthenticated, user } = useAuth();
  const { activeOrganizationId, isAllOrganizations } = useActiveOrg();
  const router = useRouter();
  const [tab, setTab] = useState<Tab>('upcoming');
  const [items, setItems] = useState<NightHistoryItem[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [detailId, setDetailId] = useState<string | null>(null);
  const [bookings, setBookings] = useState<MyNightBooking[]>([]);
  const [showHostedTab, setShowHostedTab] = useState(false);
  const [cancelId, setCancelId] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const loadBookings = useCallback(() => {
    setLoading(true);
    nightsApi.listMyBookings().then((res) => {
      if (res.data) setBookings(res.data);
      setLoading(false);
    });
  }, []);

  const loadHistory = useCallback(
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
    if (authLoading) return;
    if (!isAuthenticated) {
      router.push('/auth/login');
      return;
    }
    if (isSuperAdmin(user)) {
      router.replace('/admin');
    }
  }, [authLoading, isAuthenticated, user, router]);

  useEffect(() => {
    if (!isAuthenticated || isSuperAdmin(user)) return;
    nightsApi.listHostedHistory({ skip: 0, limit: 1 }).then((res) => {
      if (res.data) setShowHostedTab(res.data.total > 0);
    });
  }, [isAuthenticated, user]);

  useEffect(() => {
    if (!isAuthenticated || isSuperAdmin(user)) return;
    setDetailId(null);
    if (tab === 'upcoming') {
      setItems([]);
      setTotal(0);
      loadBookings();
    } else {
      setItems([]);
      setTotal(0);
      loadHistory(true);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isAuthenticated, user, tab]);

  const confirmCancel = async () => {
    if (!cancelId) return;
    setBusy(true);
    await nightsApi.cancelBooking(cancelId);
    setBusy(false);
    setCancelId(null);
    loadBookings();
  };

  if (!isAuthenticated || isSuperAdmin(user)) return null;

  const now = new Date();
  const upcomingBookings = bookings.filter((b) => new Date(b.occurrence_starts_at) > now);
  const visibleUpcoming =
    isAllOrganizations || !activeOrganizationId
      ? upcomingBookings
      : upcomingBookings.filter((b) => b.organization_id === activeOrganizationId);

  const hasMore = items.length < total;

  const selectRow = (id: string) => {
    setDetailId((prev) => (prev === id ? null : id));
  };

  const tabButtonClass = (active: boolean) =>
    `px-4 py-2 text-sm font-medium border-b-2 -mb-px ${
      active
        ? 'border-[var(--color-primary)] text-[var(--color-primary)]'
        : 'border-transparent text-slate-600 dark:text-slate-400'
    }`;

  const upcomingContent = (
    <>
      {loading ? (
        <p className="text-slate-600 dark:text-slate-300">{tCommon('loading')}</p>
      ) : visibleUpcoming.length === 0 ? (
        <Card className="p-6 text-slate-600 dark:text-slate-300">{t('emptyUpcoming')}</Card>
      ) : (
        <ul className="space-y-3">
          {visibleUpcoming.map((b) => (
            <li key={b.id}>
              <Card className="p-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
                <div>
                  <p className="font-medium text-slate-900 dark:text-white">{b.table_title}</p>
                  <p className="text-sm text-slate-600 dark:text-slate-300">
                    {b.organization_name} ·{' '}
                    {formatWhen(b.occurrence_starts_at, b.organization_timezone)}
                  </p>
                  <p className="text-sm text-slate-500">
                    {b.status === 'WAITING_LIST' ? t('statusWaitlist') : t('statusConfirmed')}
                    {b.player_payments_enabled && b.paid ? ` · ${t('paid')}` : ''}
                  </p>
                </div>
                <div className="flex gap-2 shrink-0">
                  <Link
                    href={scopedPath(b.organization_slug, `/nights/tables/${b.night_table_id}`)}
                  >
                    <Button variant="ghost" size="sm">
                      {t('viewTable')}
                    </Button>
                  </Link>
                  <Button variant="secondary" size="sm" onClick={() => setCancelId(b.id)}>
                    {b.status === 'WAITING_LIST' ? t('leaveWaitlist') : t('cancelBooking')}
                  </Button>
                </div>
              </Card>
            </li>
          ))}
        </ul>
      )}
    </>
  );

  const historyListContent = (
    <>
      {loading && items.length === 0 ? (
        <p className="text-slate-600 dark:text-slate-300">{tCommon('loading')}</p>
      ) : items.length === 0 ? (
        <Card className="p-6 text-slate-600 dark:text-slate-300">{t('empty')}</Card>
      ) : (
        <>
          <ul className="space-y-3">
            {items.map((row) => {
              const selected = detailId === row.id;
              return (
                <li key={row.id}>
                  <Card
                    variant="interactive"
                    role="button"
                    tabIndex={0}
                    aria-pressed={selected}
                    className={cn(
                      'p-4 transition-colors',
                      selected && 'border-ludis-primary ring-1 ring-ludis-primary/30'
                    )}
                    onClick={() => selectRow(row.id)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' || e.key === ' ') {
                        e.preventDefault();
                        selectRow(row.id);
                      }
                    }}
                  >
                    <p className="font-medium text-slate-900 dark:text-white">{row.title}</p>
                    <p className="text-sm text-slate-600 dark:text-slate-300 mt-1">
                      {row.organization_name} ·{' '}
                      {formatWhen(row.occurrence_starts_at, row.organization_timezone)}
                    </p>
                    {row.game_system_name && (
                      <p className="text-sm text-slate-500 dark:text-slate-400 mt-0.5">
                        {row.game_system_name}
                      </p>
                    )}
                  </Card>
                </li>
              );
            })}
          </ul>
          {hasMore && (
            <div className="flex justify-center pt-2">
              <Button variant="secondary" disabled={loading} onClick={() => loadHistory(false)}>
                {loading ? tCommon('loading') : t('loadMore')}
              </Button>
            </div>
          )}
        </>
      )}
    </>
  );

  return (
    <div
      className={cn(
        'mx-auto mt-8 px-4 space-y-4',
        tab === 'upcoming' ? 'max-w-3xl' : 'max-w-6xl'
      )}
    >
      <h1 className="text-2xl font-semibold text-slate-900 dark:text-white">{t('title')}</h1>

      <div className="flex gap-2 border-b border-slate-200 dark:border-slate-700">
        <button type="button" className={tabButtonClass(tab === 'upcoming')} onClick={() => setTab('upcoming')}>
          {t('tabUpcoming')}
        </button>
        <button type="button" className={tabButtonClass(tab === 'played')} onClick={() => setTab('played')}>
          {t('tabPlayed')}
        </button>
        {showHostedTab && (
          <button type="button" className={tabButtonClass(tab === 'hosted')} onClick={() => setTab('hosted')}>
            {t('tabHosted')}
          </button>
        )}
      </div>

      {tab === 'upcoming' ? (
        <div className="min-w-0 space-y-3">{upcomingContent}</div>
      ) : (
        <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(18rem,24rem)] lg:items-start">
          <div className="min-w-0 space-y-3">{historyListContent}</div>
          <SessionHistoryDetail nightTableId={detailId} variant="personal" showPayments={false} />
        </div>
      )}

      <ConfirmDialog
        isOpen={!!cancelId}
        onClose={() => setCancelId(null)}
        onConfirm={confirmCancel}
        title={t('cancelTitle')}
        message={t('cancelMessage')}
        confirmLabel={tCommon('confirm')}
        isLoading={busy}
      />
    </div>
  );
}