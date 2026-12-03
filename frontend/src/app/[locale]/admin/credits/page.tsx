'use client';

import { useCallback, useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import {
  gmCreditsApi,
  type GmCreditAdminOverview,
  type GmCreditRedemption,
  type GmCreditStore,
} from '@/lib/api/endpoints/gmCredits';
import { AdminPageHeader } from '@/components/admin/AdminPageHeader';
import { OrgScopeEmptyState } from '@/components/admin/OrgScopeEmptyState';
import { useAdminOrgScope } from '@/hooks/useAdminOrgScope';
import { Badge, Button, Card, ConfirmDialog, Input } from '@/components/ui';
import { useToast } from '@/contexts/ToastContext';
import { apiErrorMessage } from '@/lib/api/client';

export default function AdminGmCreditsPage() {
  const t = useTranslations('SuperAdmin.credits');
  const { showOrgPicker, lockedOrgId } = useAdminOrgScope();
  const { showError, showSuccess } = useToast();

  const [overview, setOverview] = useState<GmCreditAdminOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [toggleConfirm, setToggleConfirm] = useState<boolean | null>(null);
  const [storeName, setStoreName] = useState('');
  const [storeUrl, setStoreUrl] = useState('');
  const [creditPerSession, setCreditPerSession] = useState('1');
  const [savingCreditAmount, setSavingCreditAmount] = useState(false);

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
  };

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

          <Card className="p-4 space-y-3 overflow-x-auto">
            <h2 className="font-semibold">{t('hostsTitle')}</h2>
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left border-b" style={{ borderColor: 'var(--color-border)' }}>
                  <th className="p-2">{t('colHost')}</th>
                  <th className="p-2">{t('colAvailable')}</th>
                  <th className="p-2">{t('colReserved')}</th>
                  <th className="p-2">{t('colPending')}</th>
                </tr>
              </thead>
              <tbody>
                {overview.hosts.map((host) => (
                  <tr key={host.user_id} className="border-b" style={{ borderColor: 'var(--color-border)' }}>
                    <td className="p-2">{host.full_name || host.email}</td>
                    <td className="p-2">{host.available}</td>
                    <td className="p-2">{host.reserved}</td>
                    <td className="p-2">{host.pending_requested_count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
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