'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import { useTranslations } from 'next-intl';
import {
  gmCreditsApi,
  type GmCreditAdminOverview,
  type GmCreditRedemption,
  type GmCreditAdminTransaction,
  type GmCreditHostSummary,
  type GmCreditStore,
} from '@/lib/api/endpoints/gmCredits';
import { formatDate, formatTime } from '@/lib/utils';
import { AdminPageHeader } from '@/components/admin/AdminPageHeader';
import { OrgScopeEmptyState } from '@/components/admin/OrgScopeEmptyState';
import { useAdminOrgScope } from '@/hooks/useAdminOrgScope';
import { Badge, Button, Card, ConfirmDialog, Input } from '@/components/ui';
import { DataGrid, type DataGridColumn } from '@/components/ui/DataGrid';
import {
  downloadGmCreditHostsCsv,
  filterGmCreditHostsBySearch,
  hostDisplayName,
  paginateGmCreditHosts,
  sortGmCreditHosts,
} from '@/lib/gmCreditHosts';
import { useToast } from '@/contexts/ToastContext';
import { apiErrorMessage } from '@/lib/api/client';

export default function AdminGmCreditsPage() {
  const t = useTranslations('SuperAdmin.credits');
  const tc = useTranslations('Common');
  const { showOrgPicker, lockedOrgId } = useAdminOrgScope();
  const { showError, showSuccess } = useToast();

  const [overview, setOverview] = useState<GmCreditAdminOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [toggleConfirm, setToggleConfirm] = useState<boolean | null>(null);
  const [storeName, setStoreName] = useState('');
  const [storeUrl, setStoreUrl] = useState('');
  const [creditPerSession, setCreditPerSession] = useState('1');
  const [savingCreditAmount, setSavingCreditAmount] = useState(false);
  const [hostSearch, setHostSearch] = useState('');
  const [hostSort, setHostSort] = useState('-available');
  const [hostSkip, setHostSkip] = useState(0);
  const [hostPageSize, setHostPageSize] = useState(50);

  const [txRows, setTxRows] = useState<GmCreditAdminTransaction[]>([]);
  const [txTotal, setTxTotal] = useState(0);
  const [txLoading, setTxLoading] = useState(false);
  const [txQ, setTxQ] = useState('');
  const [txAmount, setTxAmount] = useState('');
  const [txDateFrom, setTxDateFrom] = useState('');
  const [txDateTo, setTxDateTo] = useState('');
  const [txAppliedQ, setTxAppliedQ] = useState('');
  const [txAppliedAmount, setTxAppliedAmount] = useState<number | undefined>();
  const [txAppliedDateFrom, setTxAppliedDateFrom] = useState('');
  const [txAppliedDateTo, setTxAppliedDateTo] = useState('');
  const [txSort, setTxSort] = useState('-created_at');
  const [txSkip, setTxSkip] = useState(0);
  const [txPageSize, setTxPageSize] = useState(50);
  const [txDownloading, setTxDownloading] = useState(false);

  useEffect(() => {
    setHostSearch('');
    setHostSkip(0);
    setTxQ('');
    setTxAmount('');
    setTxDateFrom('');
    setTxDateTo('');
    setTxAppliedQ('');
    setTxAppliedAmount(undefined);
    setTxAppliedDateFrom('');
    setTxAppliedDateTo('');
    setTxSkip(0);
  }, [lockedOrgId]);

  const load = useCallback(async () => {
    if (!lockedOrgId) {
      setOverview(null);
      setLoading(false);
      return;
    }
    setLoading(true);
    const res = await gmCreditsApi.adminOverview(lockedOrgId);
    setLoading(false);
    if (res.error) {
      showError(apiErrorMessage(res.error));
      return;
    }
    const data = res.data ?? null;
    setOverview(data);
    if (data) {
      setCreditPerSession(String(data.gm_credit_per_session ?? 1));
    }
  }, [lockedOrgId, showError]);

  useEffect(() => {
    load();
  }, [load]);

  const loadTransactions = useCallback(async () => {
    if (!lockedOrgId) {
      setTxRows([]);
      setTxTotal(0);
      return;
    }
    setTxLoading(true);
    const res = await gmCreditsApi.listAdminTransactions(lockedOrgId, {
      q: txAppliedQ || undefined,
      amount: txAppliedAmount,
      date_from: txAppliedDateFrom ? `${txAppliedDateFrom}T00:00:00Z` : undefined,
      date_to: txAppliedDateTo ? `${txAppliedDateTo}T23:59:59Z` : undefined,
      sort: txSort,
      skip: txSkip,
      limit: txPageSize,
    });
    setTxLoading(false);
    if (res.error) {
      showError(apiErrorMessage(res.error));
      return;
    }
    if (res.data) {
      setTxRows(res.data.items);
      setTxTotal(res.data.total);
    }
  }, [
    lockedOrgId,
    showError,
    txAppliedQ,
    txAppliedAmount,
    txAppliedDateFrom,
    txAppliedDateTo,
    txSort,
    txSkip,
    txPageSize,
  ]);

  useEffect(() => {
    if (lockedOrgId && overview) {
      void loadTransactions();
    }
  }, [lockedOrgId, overview, loadTransactions]);

  const applyTransactionFilters = () => {
    const parsed = txAmount.trim() === '' ? undefined : Number(txAmount);
    if (txAmount.trim() !== '' && (!Number.isFinite(parsed) || parsed! < 0)) {
      return;
    }
    setTxAppliedQ(txQ.trim());
    setTxAppliedAmount(parsed);
    setTxAppliedDateFrom(txDateFrom);
    setTxAppliedDateTo(txDateTo);
    setTxSkip(0);
  };

  const saveCreditPerSession = async () => {
    if (!lockedOrgId) return;
    const amount = Number(creditPerSession);
    if (!Number.isFinite(amount) || amount < 0 || amount > 100) return;
    setSavingCreditAmount(true);
    const res = await gmCreditsApi.setCreditPerSession(lockedOrgId, amount);
    setSavingCreditAmount(false);
    if (res.error) {
      showError(apiErrorMessage(res.error));
      return;
    }
    showSuccess(t('creditPerSessionSaved'));
    setOverview(res.data ?? null);
  };

  const applyToggle = async (enabled: boolean) => {
    if (!lockedOrgId) return;
    const res = await gmCreditsApi.setEnabled(lockedOrgId, enabled);
    setToggleConfirm(null);
    if (res.error) {
      showError(apiErrorMessage(res.error));
      return;
    }
    showSuccess(enabled ? t('enabledSuccess') : t('disabledSuccess'));
    setOverview(res.data ?? null);
  };

  const addStore = async () => {
    if (!lockedOrgId || !storeName.trim()) return;
    const res = await gmCreditsApi.createStore(lockedOrgId, {
      name: storeName.trim(),
      url: storeUrl.trim() || undefined,
    });
    if (res.error) {
      showError(apiErrorMessage(res.error));
      return;
    }
    setStoreName('');
    setStoreUrl('');
    showSuccess(t('storeAdded'));
    await load();
  };

  const archiveStore = async (store: GmCreditStore) => {
    if (!lockedOrgId) return;
    const res = await gmCreditsApi.archiveStore(lockedOrgId, store.id);
    if (res.error) {
      showError(apiErrorMessage(res.error));
      return;
    }
    showSuccess(t('storeArchived'));
    await load();
  };

  const actOnRedemption = async (
    redemption: GmCreditRedemption,
    action: 'accept' | 'reject' | 'complete'
  ) => {
    if (!lockedOrgId) return;
    const fn =
      action === 'accept'
        ? gmCreditsApi.acceptRedemption
        : action === 'reject'
          ? gmCreditsApi.rejectRedemption
          : gmCreditsApi.completeRedemption;
    const res = await fn(lockedOrgId, redemption.id);
    if (res.error) {
      showError(apiErrorMessage(res.error));
      return;
    }
    showSuccess(t(`action_${action}Success`));
    await load();
    await loadTransactions();
  };

  const filteredSortedHosts = useMemo(() => {
    const hosts = overview?.hosts ?? [];
    const filtered = filterGmCreditHostsBySearch(hosts, hostSearch);
    return sortGmCreditHosts(filtered, hostSort);
  }, [overview?.hosts, hostSearch, hostSort]);

  const hostRows = useMemo(
    () => paginateGmCreditHosts(filteredSortedHosts, hostSkip, hostPageSize),
    [filteredSortedHosts, hostSkip, hostPageSize]
  );

  const hostColumns = useMemo((): DataGridColumn<GmCreditHostSummary>[] => {
    return [
      {
        id: 'host',
        header: t('colHost'),
        sortable: true,
        sortKey: 'host',
        cell: (row) => hostDisplayName(row),
        mobileLabel: t('colHost'),
      },
      {
        id: 'email',
        header: t('colEmail'),
        sortable: true,
        sortKey: 'email',
        cell: (row) => row.email,
        hideOnMobile: true,
      },
      {
        id: 'available',
        header: t('colAvailable'),
        sortable: true,
        sortKey: 'available',
        cell: (row) => row.available,
      },
      {
        id: 'reserved',
        header: t('colReserved'),
        sortable: true,
        sortKey: 'reserved',
        cell: (row) => row.reserved,
        hideOnMobile: true,
      },
      {
        id: 'pending',
        header: t('colPending'),
        sortable: true,
        sortKey: 'pending_requested_count',
        cell: (row) => row.pending_requested_count,
      },
    ];
  }, [t]);

  const txColumns = useMemo((): DataGridColumn<GmCreditAdminTransaction>[] => {
    return [
      {
        id: 'when',
        header: t('colWhen'),
        sortable: true,
        sortKey: 'created_at',
        cell: (row) => (
          <span>
            {formatDate(row.created_at)} {formatTime(row.created_at)}
          </span>
        ),
        mobileLabel: t('colWhen'),
      },
      {
        id: 'user',
        header: t('colUser'),
        sortable: true,
        sortKey: 'user_name',
        cell: (row) => (
          <span title={row.user_email}>{row.user_name || row.user_email}</span>
        ),
      },
      {
        id: 'amount',
        header: t('colAmount'),
        sortable: true,
        sortKey: 'amount',
        cell: (row) => row.amount,
      },
      {
        id: 'kind',
        header: t('colKind'),
        cell: (row) => {
          const key = `kind_${row.kind}`;
          if (key === 'kind_EARNED' || key === 'kind_MIGRATION' || key === 'kind_REDEMPTION') {
            return t(key);
          }
          return row.kind;
        },
        hideOnMobile: true,
      },
      {
        id: 'detail',
        header: t('colDetail'),
        cell: (row) => (
          <span className="flex flex-wrap items-center gap-2">
            <span>{row.detail ?? '—'}</span>
            {row.kind === 'REDEMPTION' && row.status ? (
              <Badge size="sm">{t(`status_${row.status}`)}</Badge>
            ) : null}
          </span>
        ),
      },
    ];
  }, [t]);

  if (showOrgPicker || !lockedOrgId) {
    return (
      <div className="space-y-6">
        <AdminPageHeader title={t('title')} description={t('description')} />
        <OrgScopeEmptyState />
      </div>
    );
  }

  const activeStores = overview?.stores.filter((s) => !s.archived_at) ?? [];
  const requested = overview?.redemptions.filter((r) => r.status === 'REQUESTED') ?? [];
  const accepted = overview?.redemptions.filter((r) => r.status === 'ACCEPTED') ?? [];

  return (
    <div className="space-y-6">
      <AdminPageHeader title={t('title')} description={t('description')} />

      {loading ? (
        <p className="text-sm text-muted">{t('loading')}</p>
      ) : overview ? (
        <>
          <Card className="p-4 space-y-3">
            <motionFeatureLabel
              enabled={overview.gm_credits_enabled}
              labelOn={t('toggleOn')}
              labelOff={t('toggleOff')}
            />
            <p className="text-sm" style={{ color: 'var(--color-text-secondary)' }}>
              {t('toggleHint')}
            </p>
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={() => setToggleConfirm(!overview.gm_credits_enabled)}
            >
              {overview.gm_credits_enabled ? t('disableAction') : t('enableAction')}
            </Button>
          </Card>

          <Card className="p-4 space-y-3">
            <h2 className="font-semibold">{t('creditPerSessionTitle')}</h2>
            <p className="text-sm" style={{ color: 'var(--color-text-secondary)' }}>
              {t('creditPerSessionHint')}
            </p>
            <div className="flex flex-wrap gap-2 items-end">
              <Input
                type="number"
                min={0}
                max={100}
                label={t('creditPerSessionLabel')}
                value={creditPerSession}
                onChange={(e) => setCreditPerSession(e.target.value)}
              />
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={() => void saveCreditPerSession()}
                disabled={savingCreditAmount}
                isLoading={savingCreditAmount}
              >
                {t('creditPerSessionSave')}
              </Button>
            </div>
          </Card>

          <Card className="p-4 space-y-4">
            <h2 className="font-semibold">{t('storesTitle')}</h2>
            <div className="flex flex-col sm:flex-row gap-2">
              <Input
                placeholder={t('storeNamePlaceholder')}
                value={storeName}
                onChange={(e) => setStoreName(e.target.value)}
              />
              <Input
                placeholder={t('storeUrlPlaceholder')}
                value={storeUrl}
                onChange={(e) => setStoreUrl(e.target.value)}
              />
              <Button type="button" onClick={addStore} disabled={!storeName.trim()}>
                {t('addStore')}
              </Button>
            </div>
            <ul className="space-y-2">
              {activeStores.length === 0 ? (
                <li className="text-sm text-muted">{t('noStores')}</li>
              ) : (
                activeStores.map((store) => (
                  <li
                    key={store.id}
                    className="flex flex-wrap items-center justify-between gap-2 border rounded-lg p-2"
                    style={{ borderColor: 'var(--color-border)' }}
                  >
                    <div>
                      <span className="font-medium">{store.name}</span>
                      {store.url ? (
                        <a
                          href={store.url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="ml-2 text-sm underline"
                        >
                          {t('storeLink')}
                        </a>
                      ) : null}
                    </div>
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      onClick={() => archiveStore(store)}
                    >
                      {t('archiveStore')}
                    </Button>
                  </li>
                ))
              )}
            </ul>
          </Card>

          <Card className="p-4 space-y-4 overflow-x-auto">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <h2 className="font-semibold">{t('hostsTitle')}</h2>
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={() => downloadGmCreditHostsCsv(filteredSortedHosts)}
              >
                {t('downloadCsv')}
              </Button>
            </div>
            <Input
              placeholder={t('searchPlaceholder')}
              value={hostSearch}
              onChange={(e) => {
                setHostSearch(e.target.value);
                setHostSkip(0);
              }}
            />
            <DataGrid
              columns={hostColumns}
              rows={hostRows}
              rowKey={(row) => row.user_id}
              sort={hostSort}
              onSortChange={(s) => {
                setHostSort(s);
                setHostSkip(0);
              }}
              total={filteredSortedHosts.length}
              skip={hostSkip}
              pageSize={hostPageSize}
              onPageChange={setHostSkip}
              onPageSizeChange={(size) => {
                setHostPageSize(size);
                setHostSkip(0);
              }}
              emptyMessage={t('emptyHosts')}
              previousLabel={tc('previous')}
              nextLabel={tc('next')}
              pageSummary={(from, to, total) => t('pageSummary', { from, to, total })}
            />
          </Card>

          {(requested.length > 0 || accepted.length > 0) && (
            <Card className="p-4 space-y-4">
              <h2 className="font-semibold">{t('requestsTitle')}</h2>
              {[...requested, ...accepted].map((redemption) => (
                <div
                  key={redemption.id}
                  className="flex flex-wrap items-center justify-between gap-2 border rounded-lg p-3"
                  style={{ borderColor: 'var(--color-border)' }}
                >
                  <div>
                    <p className="font-medium">
                      {redemption.amount} → {redemption.store_name}
                    </p>
                    <p className="text-xs text-muted">
                      {t('status')}: <Badge>{t(`status_${redemption.status}`)}</Badge>
                    </p>
                  </div>
                  <div className="flex gap-2">
                    {redemption.status === 'REQUESTED' && (
                      <>
                        <Button
                          type="button"
                          size="sm"
                          onClick={() => actOnRedemption(redemption, 'accept')}
                        >
                          {t('accept')}
                        </Button>
                        <Button
                          type="button"
                          variant="secondary"
                          size="sm"
                          onClick={() => actOnRedemption(redemption, 'reject')}
                        >
                          {t('reject')}
                        </Button>
                      </>
                    )}
                    {redemption.status === 'ACCEPTED' && (
                      <Button
                        type="button"
                        size="sm"
                        onClick={() => actOnRedemption(redemption, 'complete')}
                      >
                        {t('complete')}
                      </Button>
                    )}
                  </div>
                </div>
              ))}
            </Card>
          )}

          <Card className="p-4 space-y-4 overflow-x-auto">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <h2 className="font-semibold">{t('historyTitle')}</h2>
              <Button
                type="button"
                variant="secondary"
                size="sm"
                disabled={txDownloading || !lockedOrgId}
                onClick={async () => {
                  if (!lockedOrgId) return;
                  setTxDownloading(true);
                  try {
                    await gmCreditsApi.downloadAdminTransactionsCsv(lockedOrgId, {
                      q: txAppliedQ || undefined,
                      amount: txAppliedAmount,
                      date_from: txAppliedDateFrom ? `${txAppliedDateFrom}T00:00:00Z` : undefined,
                      date_to: txAppliedDateTo ? `${txAppliedDateTo}T23:59:59Z` : undefined,
                      sort: txSort,
                    });
                  } finally {
                    setTxDownloading(false);
                  }
                }}
              >
                {t('downloadCsv')}
              </Button>
            </div>
            <div className="flex flex-wrap items-end gap-3">
              <div className="min-w-[10rem] flex-1 sm:max-w-xs">
                <Input
                  label={t('historySearchLabel')}
                  placeholder={t('historySearchPlaceholder')}
                  value={txQ}
                  onChange={(e) => setTxQ(e.target.value)}
                />
              </div>
              <div className="min-w-[10rem] flex-1 sm:max-w-[10rem]">
                <Input
                  type="number"
                  min={0}
                  label={t('historyAmountLabel')}
                  placeholder={t('historyAmountPlaceholder')}
                  value={txAmount}
                  onChange={(e) => setTxAmount(e.target.value)}
                />
              </div>
              <div className="min-w-[10rem] flex-1 sm:max-w-[10rem]">
                <Input
                  type="date"
                  label={t('historyDateFrom')}
                  value={txDateFrom}
                  onChange={(e) => setTxDateFrom(e.target.value)}
                />
              </div>
              <div className="min-w-[10rem] flex-1 sm:max-w-[10rem]">
                <Input
                  type="date"
                  label={t('historyDateTo')}
                  value={txDateTo}
                  onChange={(e) => setTxDateTo(e.target.value)}
                />
              </div>
              <Button
                type="button"
                variant="secondary"
                size="sm"
                className="shrink-0"
                onClick={applyTransactionFilters}
              >
                {t('historyApplyFilters')}
              </Button>
            </div>
            {txLoading ? (
              <p className="text-sm text-muted">{t('loading')}</p>
            ) : null}
            <DataGrid
              columns={txColumns}
              rows={txRows}
              rowKey={(row) => row.id}
              sort={txSort}
              onSortChange={(s) => {
                setTxSort(s);
                setTxSkip(0);
              }}
              total={txTotal}
              skip={txSkip}
              pageSize={txPageSize}
              onPageChange={setTxSkip}
              onPageSizeChange={(size) => {
                setTxPageSize(size);
                setTxSkip(0);
              }}
              emptyMessage={t('historyEmpty')}
              previousLabel={tc('previous')}
              nextLabel={tc('next')}
              pageSummary={(from, to, total) => t('pageSummary', { from, to, total })}
            />
          </Card>
        </>
      ) : null}

      <ConfirmDialog
        isOpen={toggleConfirm !== null}
        onClose={() => setToggleConfirm(null)}
        onConfirm={() => toggleConfirm !== null && applyToggle(toggleConfirm)}
        title={toggleConfirm ? t('confirmEnableTitle') : t('confirmDisableTitle')}
        message={toggleConfirm ? t('confirmEnableMessage') : t('confirmDisableMessage')}
        confirmLabel={toggleConfirm ? t('enableAction') : t('disableAction')}
        cancelLabel={t('cancel')}
      />
    </div>
  );
}

function motionFeatureLabel({ enabled, labelOn, labelOff }: { enabled: boolean; labelOn: string; labelOff: string }) {
  return (
    <p className="font-medium">
      {enabled ? labelOn : labelOff}
    </p>
  );
}