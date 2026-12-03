'use client';

import { useCallback, useEffect, useState } from 'react';
import { useTranslations, useLocale } from 'next-intl';
import { useRouter } from '@/i18n/routing';
import { useAuth } from '@/contexts/AuthContext';
import { useActiveOrg } from '@/contexts/ActiveOrgContext';
import { Button, Card, Input, Badge } from '@/components/ui';
import {
  nightsApi,
  type NightPaymentCollectorSession,
  type NightPaymentsNight,
} from '@/lib/api/endpoints/nights';
export default function PaymentsPage() {
  const t = useTranslations('Payments');
  const tc = useTranslations('Common');
  const locale = useLocale();
  const router = useRouter();
  const { isAuthenticated, isLoading: authLoading } = useAuth();
  const {
    activeOrganizationId,
    isAllOrganizations,
    canCollectPayments,
  } = useActiveOrg();

  const [night, setNight] = useState<NightPaymentsNight | null>(null);
  const [pickDate, setPickDate] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});
  const [busyTable, setBusyTable] = useState<string | null>(null);
  const [busyBooking, setBusyBooking] = useState<string | null>(null);

  const load = useCallback(
    async (date?: string) => {
      if (!activeOrganizationId) {
        setNight(null);
        setLoading(false);
        return;
      }
      setLoading(true);
      setError(null);
      const res = await nightsApi.getPaymentsNight(activeOrganizationId, date);
      if (res.error) {
        setError(res.error.message);
        setNight(null);
      } else if (res.data) {
        setNight(res.data);
        setPickDate(res.data.date);
      }
      setLoading(false);
    },
    [activeOrganizationId]
  );

  useEffect(() => {
    if (authLoading) return;
    if (!isAuthenticated) {
      router.replace('/auth/login');
      return;
    }
    if (!canCollectPayments) {
      router.replace('/nights');
      return;
    }
    if (isAllOrganizations) {
      setLoading(false);
      return;
    }
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- reload when org/auth gate changes, not when `load` identity changes
  }, [
    authLoading,
    isAuthenticated,
    canCollectPayments,
    isAllOrganizations,
    activeOrganizationId,
    router,
  ]);

  const formatNightDate = (isoDate: string) =>
    new Intl.DateTimeFormat(locale === 'nl' ? 'nl-NL' : 'en-US', {
      weekday: 'long',
      year: 'numeric',
      month: 'long',
      day: 'numeric',
      timeZone: night?.organization_timezone || undefined,
    }).format(new Date(`${isoDate}T12:00:00`));

  const patchSession = (tableId: string, patch: Partial<NightPaymentCollectorSession>) => {
    setNight((prev) => {
      if (!prev) return prev;
      return {
        ...prev,
        sessions: prev.sessions.map((s) =>
          s.night_table_id === tableId ? { ...s, ...patch } : s
        ),
      };
    });
  };

  const togglePlayerPaid = async (
    session: NightPaymentCollectorSession,
    bookingId: string,
    paid: boolean
  ) => {
    const prevPlayers = session.players;
    const nextPlayers = prevPlayers.map((p) =>
      p.booking_id === bookingId ? { ...p, paid } : p
    );
    const optimisticPaid = nextPlayers.filter((p) => p.paid).length;
    patchSession(session.night_table_id, {
      players: nextPlayers,
      paid_count: optimisticPaid,
    });
    setBusyBooking(bookingId);
    setError(null);
    const res = await nightsApi.collectorUpdateTablePayments(
      session.night_table_id,
      nextPlayers.map((p) => ({ booking_id: p.booking_id, paid: p.paid }))
    );
    setBusyBooking(null);
    if (res.error) {
      patchSession(session.night_table_id, {
        players: prevPlayers,
        paid_count: session.paid_count,
      });
      setError(res.error.message);
      return;
    }
    if (res.data) {
      patchSession(session.night_table_id, {
        players: res.data.players,
        paid_count: res.data.paid_count,
        confirmed_count: res.data.confirmed_count,
        status: res.data.status,
      });
    }
  };

  const setTablePaid = async (session: NightPaymentCollectorSession) => {
    if (
      session.confirmed_count > 0 &&
      session.paid_count >= session.confirmed_count
    ) {
      return;
    }
    const payments = session.players.map((p) => ({
      booking_id: p.booking_id,
      paid: true,
    }));
    setBusyTable(session.night_table_id);
    setError(null);
    const res = await nightsApi.collectorUpdateTablePayments(
      session.night_table_id,
      payments
    );
    setBusyTable(null);
    if (res.error) {
      setError(res.error.message);
      return;
    }
    if (res.data) {
      patchSession(session.night_table_id, {
        players: res.data.players,
        paid_count: res.data.paid_count,
        confirmed_count: res.data.confirmed_count,
        status: res.data.status,
      });
    }
  };

  if (isAllOrganizations) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-8">
        <h1 className="text-2xl font-semibold text-slate-900 dark:text-white mb-2">
          {t('title')}
        </h1>
        <p className="text-slate-600 dark:text-slate-300">{t('pickOrganization')}</p>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-3xl px-4 py-6 space-y-4 pb-24">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900 dark:text-white">
          {t('title')}
        </h1>
        {night ? (
          <p className="text-slate-600 dark:text-slate-300 mt-1">
            {formatNightDate(night.date)}
          </p>
        ) : null}
      </div>

      <Card className="p-4 flex flex-wrap items-end gap-3">
        <motionDateNav
          disabled={loading}
          previousDate={night?.previous_date}
          nextDate={night?.next_date}
          onPrev={() => night?.previous_date && void load(night.previous_date)}
          onNext={() => night?.next_date && void load(night.next_date)}
          prevLabel={t('previousNight')}
          nextLabel={t('nextNight')}
        />
        <Input
          type="date"
          label={t('jumpToDate')}
          value={pickDate}
          onChange={(e) => {
            setPickDate(e.target.value);
            if (e.target.value) void load(e.target.value);
          }}
          className="min-w-[11rem]"
        />
      </Card>

      {error ? <p className="text-sm text-red-600">{error}</p> : null}
      {loading ? <p className="text-slate-600">{tc('loading')}</p> : null}

      {!loading && night && night.sessions.length === 0 ? (
        <p className="text-slate-600 dark:text-slate-300">{t('emptyNight')}</p>
      ) : null}

      <ul className="space-y-3">
        {night?.sessions.map((session) => {
          const open = expanded[session.night_table_id];
          const allPaid =
            session.confirmed_count > 0 &&
            session.paid_count >= session.confirmed_count;
          return (
            <li key={session.night_table_id}>
              <Card className="p-4 space-y-3">
                <button
                  type="button"
                  className="w-full text-left space-y-1"
                  onClick={() =>
                    setExpanded((e) => ({
                      ...e,
                      [session.night_table_id]: !open,
                    }))
                  }
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="min-w-0">
                      <p className="font-medium text-slate-900 dark:text-white">
                        {session.title}
                      </p>
                      <p className="text-sm text-slate-600 dark:text-slate-400">
                        {session.host_name}
                      </p>
                    </div>
                    <Badge size="sm" variant={allPaid ? 'success' : 'default'}>
                      {t('paidSummary', {
                        paid: session.paid_count,
                        total: session.confirmed_count,
                      })}
                    </Badge>
                  </div>
                  <p className="text-xs text-ludis-primary">{open ? t('collapse') : t('expand')}</p>
                </button>

                {open ? (
                  <div className="space-y-3 pt-2 border-t border-slate-200 dark:border-slate-700">
                    <Button
                      size="sm"
                      variant="secondary"
                      disabled={allPaid || busyTable === session.night_table_id}
                      onClick={() => void setTablePaid(session)}
                    >
                      {t('setTablePaid')}
                    </Button>
                    <ul className="space-y-2">
                      {session.players.map((player) => (
                        <li
                          key={player.booking_id}
                          className="flex items-center justify-between gap-3"
                        >
                          <span className="text-sm text-slate-900 dark:text-white">
                            {player.display_name}
                          </span>
                          <button
                            type="button"
                            disabled={busyBooking === player.booking_id}
                            className="rounded-full focus:outline-none focus-visible:ring-2 focus-visible:ring-ludis-primary disabled:opacity-50"
                            onClick={() =>
                              void togglePlayerPaid(
                                session,
                                player.booking_id,
                                !player.paid
                              )
                            }
                          >
                            <Badge
                              variant={player.paid ? 'success' : 'default'}
                              size="md"
                              className="cursor-pointer min-w-[4.5rem] justify-center py-1.5"
                            >
                              {player.paid ? t('paid') : t('unpaid')}
                            </Badge>
                          </button>
                        </li>
                      ))}
                    </ul>
                  </div>
                ) : null}
              </Card>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

function motionDateNav({
  previousDate,
  nextDate,
  onPrev,
  onNext,
  prevLabel,
  nextLabel,
  disabled,
}: {
  previousDate?: string | null;
  nextDate?: string | null;
  onPrev: () => void;
  onNext: () => void;
  prevLabel: string;
  nextLabel: string;
  disabled: boolean;
}) {
  return (
    <div className="flex gap-2">
      <Button
        variant="secondary"
        size="sm"
        disabled={disabled || !previousDate}
        onClick={onPrev}
      >
        {prevLabel}
      </Button>
      <Button
        variant="secondary"
        size="sm"
        disabled={disabled || !nextDate}
        onClick={onNext}
      >
        {nextLabel}
      </Button>
    </div>
  );
}