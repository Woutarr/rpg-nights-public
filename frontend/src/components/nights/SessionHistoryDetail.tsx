'use client';

import { type ReactNode, useEffect, useMemo, useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import { Card, Button } from '@/components/ui';
import { Link } from '@/i18n/routing';
import { nightsApi, type NightHistoryDetail } from '@/lib/api/endpoints/nights';
import { cn } from '@/lib/utils';
import { formatSessionOccurrenceWindow } from '@/components/nights/sessionHistoryFormat';
import { SessionHistoryDescriptionCollapsible } from '@/components/nights/SessionHistoryDescriptionCollapsible';
import { BookingSettlementBadge } from '@/components/nights/BookingSettlementBadge';
import { BookingSettlementCycleButton } from '@/components/nights/BookingSettlementCycleButton';
import type { BookingSettlement } from '@/lib/bookingSettlement';

export type SessionHistoryDetailVariant = 'personal' | 'admin';
export type SessionHistoryPaymentMode = 'off' | 'badge' | 'edit';

export interface SessionHistoryDetailProps {
  nightTableId: string | null;
  variant?: SessionHistoryDetailVariant;
  showPayments?: boolean;
  paymentMode?: SessionHistoryPaymentMode;
  paymentBusy?: boolean;
  allowRemovePlayer?: boolean;
  onPaymentChange?: (
    bookingId: string,
    settlement: BookingSettlement
  ) => void | Promise<void>;
  onRemovePlayer?: (bookingId: string) => void | Promise<void>;
  onDetailLoaded?: (detail: NightHistoryDetail) => void;
  onDetailError?: (message: string | null) => void;
  actionsFooter?: ReactNode;
  statusControl?: ReactNode;
  reloadKey?: number;
  /** When set, renders this detail instead of refetched data (e.g. after local payment patch). */
  detailOverride?: NightHistoryDetail | null;
  className?: string;
}

function MetaRow({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-0.5">
      <dt className="font-medium text-slate-900 dark:text-white">{label}</dt>
      <dd className="text-slate-600 dark:text-slate-300">{children}</dd>
    </div>
  );
}

export function SessionHistoryDetail({
  nightTableId,
  variant = 'personal',
  showPayments = false,
  paymentMode = 'off',
  paymentBusy = false,
  allowRemovePlayer = false,
  onPaymentChange,
  onRemovePlayer,
  onDetailLoaded,
  onDetailError,
  actionsFooter,
  statusControl,
  reloadKey = 0,
  detailOverride = null,
  className,
}: SessionHistoryDetailProps) {
  const locale = useLocale();
  const t = useTranslations('SessionHistory');
  const tc = useTranslations('Common');
  const ts = useTranslations('SuperAdmin.sessions');
  const settlementLabels = useMemo(
    () => ({
      paid: t('paid'),
      unpaid: t('unpaid'),
      no_show: t('noShow'),
    }),
    [t]
  );
  const [detail, setDetail] = useState<NightHistoryDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!nightTableId) {
      setDetail(null);
      setError(null);
      onDetailError?.(null);
      return;
    }
    let cancelled = false;
    setLoading(true);
    setError(null);
    nightsApi.getHistoryDetail(nightTableId).then((res) => {
      if (cancelled) return;
      if (res.error) {
        setError(res.error.message);
        onDetailError?.(res.error.message);
        setDetail(null);
      } else if (res.data) {
        setDetail(res.data);
        onDetailLoaded?.(res.data);
        onDetailError?.(null);
      }
      setLoading(false);
    });
    return () => {
      cancelled = true;
    };
  }, [nightTableId, reloadKey]);

  const activeDetail = detailOverride ?? detail;

  const paymentsAllowed = activeDetail?.player_payments_enabled !== false;

  const effectivePaymentMode: SessionHistoryPaymentMode =
    !paymentsAllowed
      ? 'off'
      : paymentMode !== 'off'
        ? paymentMode
        : showPayments && variant === 'admin'
          ? 'badge'
          : showPayments
            ? 'badge'
            : 'off';

  const showPaidBadges =
    effectivePaymentMode === 'badge' &&
    (activeDetail?.confirmed_players?.some(
      (p) => p.paid !== null && p.paid !== undefined
    ) ?? false);

  if (!nightTableId) {
    return (
      <Card className={cn('p-6 text-sm text-slate-500 dark:text-slate-400', className)}>
        <p>{t('selectSession')}</p>
      </Card>
    );
  }

  const occurrenceLabel =
    activeDetail && !loading
      ? formatSessionOccurrenceWindow(
          activeDetail.occurrence_starts_at,
          activeDetail.occurrence_ends_at,
          activeDetail.organization_timezone,
          locale
        )
      : null;

  return (
    <Card
      className={cn(
        'p-4 lg:sticky lg:top-4 lg:max-h-[calc(100vh-6rem)] lg:overflow-y-auto',
        className
      )}
    >
      <div className="flex flex-wrap items-center gap-2 mb-3">
        <h2 className="text-lg font-semibold text-slate-900 dark:text-white">
          {activeDetail?.title ?? t('detailTitle')}
        </h2>
        {statusControl}
      </div>

      {loading && <p className="text-sm text-slate-600 dark:text-slate-300">{tc('loading')}</p>}
      {error && <p className="text-sm text-red-600 dark:text-red-400">{error}</p>}

      {activeDetail && !loading && (
        <>
          <dl className="space-y-3 text-sm">
            {variant === 'personal' && (
              <MetaRow label={t('organization')}>{activeDetail.organization_name}</MetaRow>
            )}
            {variant === 'admin' && (
              <MetaRow label={t('organization')}>{activeDetail.organization_name}</MetaRow>
            )}
            {occurrenceLabel && <MetaRow label={t('when')}>{occurrenceLabel}</MetaRow>}
            {activeDetail.game_system_name && (
              <MetaRow label={t('gameSystem')}>{activeDetail.game_system_name}</MetaRow>
            )}
            {activeDetail.venue_path && <MetaRow label={t('venue')}>{activeDetail.venue_path}</MetaRow>}
            <MetaRow label={t('gm')}>{activeDetail.host_name}</MetaRow>
            {activeDetail.language && (
              <MetaRow label={t('language')}>{activeDetail.language.toUpperCase()}</MetaRow>
            )}
            {activeDetail.description && (
              <div className="pt-1">
                <dt className="font-medium text-slate-900 dark:text-white mb-1.5">
                  {t('description')}
                </dt>
                <dd>
                  <SessionHistoryDescriptionCollapsible
                    key={activeDetail.id}
                    html={activeDetail.description}
                    showMoreLabel={t('showMore')}
                    showLessLabel={t('showLess')}
                  />
                </dd>
              </div>
            )}
            <div>
              <dt className="font-medium text-slate-900 dark:text-white mb-2">{t('players')}</dt>
              <dd>
                {activeDetail.confirmed_players.length === 0 ? (
                  <p className="text-slate-500 dark:text-slate-400">{t('noPlayers')}</p>
                ) : (
                  <ul className="space-y-2">
                    {activeDetail.confirmed_players.map((p) => (
                      <li key={p.user_id} className="flex items-center justify-between gap-2 flex-wrap">
                        <div className="flex items-center gap-2 flex-wrap min-w-0">
                          <span className="text-slate-700 dark:text-slate-200">{p.display_name}</span>
                          {effectivePaymentMode === 'edit' && p.booking_id ? (
                            <BookingSettlementCycleButton
                              paid={p.paid}
                              noShow={p.no_show}
                              disabled={paymentBusy}
                              labels={settlementLabels}
                              onChange={(settlement) => {
                                void onPaymentChange?.(p.booking_id!, settlement);
                              }}
                            />
                          ) : (
                            showPaidBadges && (
                              <BookingSettlementBadge
                                paid={p.paid}
                                noShow={p.no_show}
                                labels={settlementLabels}
                              />
                            )
                          )}
                        </div>
                        {allowRemovePlayer && p.booking_id && onRemovePlayer && (
                          <Button
                            type="button"
                            size="sm"
                            variant="ghost"
                            disabled={paymentBusy}
                            onClick={() => void onRemovePlayer(p.booking_id!)}
                          >
                            {ts('removePlayer')}
                          </Button>
                        )}
                      </li>
                    ))}
                  </ul>
                )}
              </dd>
            </div>
            {variant === 'personal' && activeDetail.viewer_role === 'HOST' && (
              <div className="pt-2">
                <Link
                  href={`/nights/suggest?fromHistory=${activeDetail.id}&organizationId=${activeDetail.organization_id}`}
                >
                  <Button type="button" size="sm" className="w-full sm:w-auto">
                    {t('runAgain')}
                  </Button>
                </Link>
              </div>
            )}
          </dl>
          {actionsFooter ? <div className="mt-4 pt-4 border-t border-slate-200 dark:border-slate-700">{actionsFooter}</div> : null}
        </>
      )}
    </Card>
  );
}