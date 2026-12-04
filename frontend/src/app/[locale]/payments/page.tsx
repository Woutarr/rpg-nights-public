'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import { useTranslations, useLocale } from 'next-intl';
import { useRouter } from '@/i18n/routing';
import { useAuth } from '@/contexts/AuthContext';
import { useActiveOrg } from '@/contexts/ActiveOrgContext';
import { Button, Card, Select, Badge } from '@/components/ui';
import {
  nightsApi,
  type NightPaymentCollectorSession,
  type NightPaymentsNight,
} from '@/lib/api/endpoints/nights';
import { formatDate, formatTime } from '@/lib/utils';
import { BookingSettlementCycleButton } from '@/components/nights/BookingSettlementCycleButton';
import {
  paymentItemFromSettlement,
  settlementFromFlags,
  type BookingSettlement,
} from '@/lib/bookingSettlement';

export default function PaymentsPage() {
  const t = useTranslations('Payments');
  const tNights = useTranslations('Nights');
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
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});
  const [rowErrors, setRowErrors] = useState<Record<string, string>>({});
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
      setLoadError(null);
      const res = await nightsApi.getPaymentsNight(activeOrganizationId, date);
      if (res.error) {
        setLoadError(res.error.message);
        setNight(null);
      } else if (res.data) {
        setNight(res.data);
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

  const settlementLabels = useMemo(
    () => ({
      paid: t('paid'),
      unpaid: t('unpaid'),
      no_show: t('noShow'),
    }),
    [t]
  );

  const dateOptions = useMemo(() => {
    if (!night?.dates?.length) return [];
    const tz = night.organization_timezone;
    return night.dates.map((opt) => ({
      value: opt.date,
      label: `${formatDate(opt.starts_at, locale, tz)} · ${formatTime(opt.starts_at, locale, tz)}`,
    }));
  }, [night?.dates, night?.organization_timezone, locale]);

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

  const clearRowError = (tableId: string) => {
    setRowErrors((prev) => {
      if (!prev[tableId]) return prev;
      const next = { ...prev };
      delete next[tableId];
      return next;
    });
  };

  const setRowError = (tableId: string, message: string) => {
    setRowErrors((prev) => ({ ...prev, [tableId]: message }));
  };

  const applyPaymentResponse = (
    tableId: string,
    res: Awaited<ReturnType<typeof nightsApi.collectorUpdateTablePayments>>
  ) => {
    if (res.error) {
      return res.error.message;
    }
    if (res.data) {
      patchSession(tableId, {
        players: res.data.players,
        paid_count: res.data.paid_count,
        confirmed_count: res.data.confirmed_count,
        status: res.data.status,
      });
    }
    return null;
  };

  const setPlayerSettlement = async (
    session: NightPaymentCollectorSession,
    bookingId: string,
    settlement: BookingSettlement
  ) => {
    const prevPlayers = session.players;
    const patch = paymentItemFromSettlement(bookingId, settlement);
    const nextPlayers = prevPlayers.map((p) =>
      p.booking_id === bookingId
        ? { ...p, paid: patch.paid, no_show: patch.no_show }
        : p
    );
    const optimisticPaid = nextPlayers.filter((p) => p.paid).length;
    patchSession(session.night_table_id, {
      players: nextPlayers,
      paid_count: optimisticPaid,
    });
    setBusyBooking(bookingId);
    clearRowError(session.night_table_id);
    const res = await nightsApi.collectorUpdateTablePayments(
      session.night_table_id,
      nextPlayers.map((p) =>
        paymentItemFromSettlement(
          p.booking_id,
          settlementFromFlags(p.paid, p.no_show)
        )
      )
    );
    setBusyBooking(null);
    const err = applyPaymentResponse(session.night_table_id, res);
    if (err) {
      patchSession(session.night_table_id, {
        players: prevPlayers,
        paid_count: session.paid_count,
      });
      setRowError(session.night_table_id, err);
    }
  };

  const setTablePayments = async (session: NightPaymentCollectorSession) => {
    if (session.confirmed_count === 0) {
      return;
    }
    const allPaid =
      session.confirmed_count > 0 &&
      session.paid_count >= session.confirmed_count;
    const targetPaid = !allPaid;
    const payments = session.players.map((p) => {
      if (p.no_show) {
        return paymentItemFromSettlement(p.booking_id, 'no_show');
      }
      return paymentItemFromSettlement(
        p.booking_id,
        targetPaid ? 'paid' : 'unpaid'
      );
    });
    setBusyTable(session.night_table_id);
    clearRowError(session.night_table_id);
    const res = await nightsApi.collectorUpdateTablePayments(
      session.night_table_id,
      payments
    );
    setBusyTable(null);
    const err = applyPaymentResponse(session.night_table_id, res);
    if (err) {
      setRowError(session.night_table_id, err);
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
      <h1 className="text-2xl font-semibold text-slate-900 dark:text-white">
        {t('title')}
      </h1>

      {dateOptions.length > 0 ? (
        <Select
          label={tNights('selectOccurrence')}
          value={night?.date ?? ''}
          onChange={(e) => {
            if (e.target.value) void load(e.target.value);
          }}
          options={dateOptions}
          disabled={loading}
        />
      ) : null}

      {loadError ? <p className="text-sm text-red-600">{loadError}</p> : null}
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
          const canToggleTablePayments = session.confirmed_count > 0;
          const rowError = rowErrors[session.night_table_id];

          return (
            <li key={session.night_table_id}>
              <Card className="p-4 space-y-3">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <button
                    type="button"
                    className="min-w-0 flex-1 text-left"
                    onClick={() =>
                      setExpanded((e) => ({
                        ...e,
                        [session.night_table_id]: !open,
                      }))
                    }
                  >
                    <p className="font-medium text-slate-900 dark:text-white">
                      {session.title}
                    </p>
                    <p className="text-sm text-slate-600 dark:text-slate-400">
                      {session.host_name}
                    </p>
                    <p className="text-xs text-ludis-primary mt-1">
                      {open ? t('collapse') : t('expand')}
                    </p>
                  </button>
                  <div className="flex flex-wrap items-center gap-2 shrink-0">
                    <Badge size="sm" variant={allPaid ? 'success' : 'default'}>
                      {t('paidSummary', {
                        paid: session.paid_count,
                        total: session.confirmed_count,
                      })}
                    </Badge>
                    <Button
                      size="sm"
                      variant="secondary"
                      disabled={
                        !canToggleTablePayments ||
                        busyTable === session.night_table_id
                      }
                      onClick={() => void setTablePayments(session)}
                    >
                      {allPaid ? t('setTableUnpaid') : t('setTablePaid')}
                    </Button>
                  </div>
                </div>

                {rowError ? (
                  <p className="text-sm text-red-600 dark:text-red-400" role="alert">
                    {rowError}
                  </p>
                ) : null}

                {open ? (
                  <ul className="space-y-2 pt-2 border-t border-slate-200 dark:border-slate-700">
                    {session.players.map((player) => (
                      <li
                        key={player.booking_id}
                        className="flex items-center justify-between gap-3"
                      >
                        <span className="text-sm text-slate-900 dark:text-white">
                          {player.display_name}
                        </span>
                        <BookingSettlementCycleButton
                          paid={player.paid}
                          noShow={player.no_show}
                          disabled={busyBooking === player.booking_id}
                          labels={settlementLabels}
                          onChange={(settlement) =>
                            void setPlayerSettlement(
                              session,
                              player.booking_id,
                              settlement
                            )
                          }
                        />
                      </li>
                    ))}
                  </ul>
                ) : null}
              </Card>
            </li>
          );
        })}
      </ul>
    </div>
  );
}