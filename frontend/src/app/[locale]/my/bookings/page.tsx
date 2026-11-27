'use client';

import { useCallback, useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { useAuth } from '@/contexts/AuthContext';
import { useActiveOrg } from '@/contexts/ActiveOrgContext';
import { scopedPath } from '@/lib/orgPaths';
import { useRouter, Link } from '@/i18n/routing';
import { Button, Card, ConfirmDialog } from '@/components/ui';
import { nightsApi, type MyNightBooking } from '@/lib/api/endpoints/nights';

function formatWhen(iso: string, timeZone?: string) {
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: 'medium',
    timeStyle: 'short',
    timeZone: timeZone || undefined,
  }).format(new Date(iso));
}

export default function MyBookingsPage() {
  const t = useTranslations('MyBookings');
  const tCommon = useTranslations('Common');
  const { isLoading: authLoading, isAuthenticated } = useAuth();
  const { activeOrganizationId, isAllOrganizations } = useActiveOrg();
  const router = useRouter();
  const [bookings, setBookings] = useState<MyNightBooking[]>([]);
  const [loading, setLoading] = useState(true);
  const [cancelId, setCancelId] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    setLoading(true);
    nightsApi.listMyBookings().then((res) => {
      if (res.data) setBookings(res.data);
      setLoading(false);
    });
  }, []);

  useEffect(() => {
    if (!authLoading && !isAuthenticated) {
      router.push('/auth/login');
    }
  }, [authLoading, isAuthenticated, router]);

  useEffect(() => {
    if (isAuthenticated) load();
  }, [isAuthenticated, load]);

  const confirmCancel = async () => {
    if (!cancelId) return;
    setBusy(true);
    await nightsApi.cancelBooking(cancelId);
    setBusy(false);
    setCancelId(null);
    load();
  };

  if (!isAuthenticated) return null;

  const visibleBookings =
    isAllOrganizations || !activeOrganizationId
      ? bookings
      : bookings.filter((b) => b.organization_id === activeOrganizationId);

  return (
    <div className="max-w-3xl mx-auto mt-8 px-4 space-y-4">
      <h1 className="text-2xl font-semibold text-slate-900 dark:text-white">{t('title')}</h1>

      {loading ? (
        <p className="text-slate-600 dark:text-slate-300">{tCommon('loading')}</p>
      ) : visibleBookings.length === 0 ? (
        <Card className="p-6 text-slate-600 dark:text-slate-300">{t('empty')}</Card>
      ) : (
        <ul className="space-y-3">
          {visibleBookings.map((b) => {
            const upcoming = new Date(b.occurrence_starts_at) > new Date();
            return (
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
                      {b.paid ? ` · ${t('paid')}` : ''}
                      {!upcoming ? ` · ${t('past')}` : ''}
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
                    {upcoming && (
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => setCancelId(b.id)}
                      >
                        {b.status === 'WAITING_LIST' ? t('leaveWaitlist') : t('cancelBooking')}
                      </Button>
                    )}
                  </div>
                </Card>
              </li>
            );
          })}
        </ul>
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