'use client';

import { formatDate } from '@/lib/utils';
import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react';
import { useTranslations } from 'next-intl';
import { useRouter } from '@/i18n/routing';
import {
  gmCreditsApi,
  type GmCreditMyOverview,
  type GmCreditRedemption,
} from '@/lib/api/endpoints/gmCredits';
import { useAuth } from '@/contexts/AuthContext';
import { useActiveOrg } from '@/contexts/ActiveOrgContext';
import { Badge, Button, Card, Input, Modal, Select } from '@/components/ui';
import { apiErrorMessage } from '@/lib/api/client';

type ModalMode = 'create' | 'edit' | null;

export default function MyCreditsPage() {
  const t = useTranslations('MyCredits');
  const { isAuthenticated, isLoading, user } = useAuth();
  const { activeOrganizationId } = useActiveOrg();
  const router = useRouter();

  const [overview, setOverview] = useState<GmCreditMyOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [modalMode, setModalMode] = useState<ModalMode>(null);
  const [editing, setEditing] = useState<GmCreditRedemption | null>(null);
  const [storeId, setStoreId] = useState('');
  const [amount, setAmount] = useState(1);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    if (!activeOrganizationId) {
      setOverview(null);
      setLoading(false);
      return;
    }
    setLoading(true);
    setError('');
    const res = await gmCreditsApi.myOverview(activeOrganizationId);
    setLoading(false);
    if (res.error) {
      setError(apiErrorMessage(res.error));
      return;
    }
    setOverview(res.data ?? null);
  }, [activeOrganizationId]);

  useEffect(() => {
    if (isLoading) return;
    if (!isAuthenticated) {
      router.push('/auth/login');
      return;
    }
    if (user?.global_role === 'SUPER_ADMIN') {
      router.replace('/admin');
      return;
    }
    load();
  }, [isLoading, isAuthenticated, user?.global_role, load, router]);

  const stores = overview?.stores ?? [];
  const canRequest =
    (overview?.balance.available ?? 0) >= 1 &&
    stores.length > 0 &&
    !overview?.active_request;

  const history = useMemo(() => {
    if (!overview) return [];
    const ledgerRows = overview.ledger.map((e) => ({
      kind: 'earned' as const,
      date: e.created_at,
      label:
        e.night_table_title && e.occurrence_starts_at
          ? t('earnedFor', { title: e.night_table_title, amount: e.amount })
          : t('earnedGeneric', { amount: e.amount }),
    }));
    const redemptionRows = overview.redemptions.map((r) => ({
      kind: 'redemption' as const,
      date: r.created_at,
      redemption: r,
      label: t('redeemedLine', {
        amount: r.amount,
        store: r.store_name,
        status: t(`status_${r.status}`),
      }),
    }));
    return [...ledgerRows, ...redemptionRows].sort(
      (a, b) => new Date(b.date).getTime() - new Date(a.date).getTime()
    );
  }, [overview, t]);

  const openCreate = () => {
    setEditing(null);
    setStoreId(stores[0]?.id ?? '');
    setAmount(1);
    setModalMode('create');
  };

  const openEdit = (row: GmCreditRedemption) => {
    setEditing(row);
    setStoreId(row.store_id);
    setAmount(row.amount);
    setModalMode('edit');
  };

  const closeModal = () => {
    setModalMode(null);
    setEditing(null);
  };

  const saveRequest = async () => {
    if (!activeOrganizationId || !storeId) return;
    setSaving(true);
    setError('');
    const res =
      modalMode === 'edit' && editing
        ? await gmCreditsApi.updateRedemption(editing.id, {
            store_id: storeId,
            amount,
          })
        : await gmCreditsApi.createRedemption(activeOrganizationId, {
            store_id: storeId,
            amount,
          });
    setSaving(false);
    if (res.error) {
      setError(apiErrorMessage(res.error));
      return;
    }
    closeModal();
    await load();
  };

  const cancelRequest = async () => {
    if (!editing) return;
    setSaving(true);
    const res = await gmCreditsApi.cancelRedemption(editing.id);
    setSaving(false);
    if (res.error) {
      setError(apiErrorMessage(res.error));
      return;
    }
    closeModal();
    await load();
  };

  if (!isAuthenticated || user?.global_role === 'SUPER_ADMIN') {
    return null;
  }

  if (!activeOrganizationId) {
    return (
      <PageShell title={t('title')}>
        <p className="text-sm">{t('pickOrg')}</p>
      </PageShell>
    );
  }

  return (
    <PageShell title={t('title')}>
      {loading ? (
        <p className="text-sm">{t('loading')}</p>
      ) : error && !overview ? (
        <p className="text-sm text-red-600">{error}</p>
      ) : overview ? (
        <div className="space-y-6">
          <Card className="p-4 flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="text-sm text-muted">{t('availableLabel')}</p>
              <p className="text-3xl font-semibold">{overview.balance.available}</p>
              {overview.balance.reserved > 0 ? (
                <p className="text-xs text-muted">
                  {t('reservedHint', { count: overview.balance.reserved })}
                </p>
              ) : null}
            </div>
            {canRequest ? (
              <Button type="button" onClick={openCreate}>
                {t('requestButton')}
              </Button>
            ) : (
              <p className="text-sm text-muted">{t('cannotRequestHint')}</p>
            )}
          </Card>

          {overview.active_request ? (
            <Card className="p-4 flex flex-wrap justify-between gap-2">
              <div>
                <p className="font-medium">{t('pendingRequest')}</p>
                <p className="text-sm">
                  {overview.active_request.amount} → {overview.active_request.store_name}
                </p>
                <Badge>{t(`status_${overview.active_request.status}`)}</Badge>
              </div>
              <Button type="button" variant="secondary" onClick={() => openEdit(overview.active_request!)}>
                {t('editRequest')}
              </Button>
            </Card>
          ) : null}

          <Card className="p-4 space-y-2">
            <h2 className="font-semibold">{t('historyTitle')}</h2>
            {history.length === 0 ? (
              <p className="text-sm text-muted">{t('historyEmpty')}</p>
            ) : (
              <ul className="space-y-2">
                {history.map((row, idx) => (
                  <li key={idx} className="text-sm border-b pb-2" style={{ borderColor: 'var(--color-border)' }}>
                    <span className="text-muted mr-2">
                      {formatDate(row.date)}
                    </span>
                    {row.label}
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      ) : null}

      <Modal
        isOpen={modalMode !== null}
        onClose={closeModal}
        title={modalMode === 'edit' ? t('modalEditTitle') : t('modalCreateTitle')}
        closeOnDismiss={modalMode === 'create'}
        footer={
          <div className="flex flex-wrap gap-2 justify-end">
            <Button type="button" variant="ghost" onClick={closeModal} disabled={saving}>
              {t('modalClose')}
            </Button>
            {modalMode === 'edit' ? (
              <Button type="button" variant="secondary" onClick={cancelRequest} disabled={saving}>
                {t('cancelRequest')}
              </Button>
            ) : null}
            <Button type="button" onClick={saveRequest} disabled={saving || !storeId}>
              {modalMode === 'edit' ? t('saveChanges') : t('submitRequest')}
            </Button>
          </div>
        }
      >
        <div className="space-y-4">
          {error ? <p className="text-sm text-red-600">{error}</p> : null}
          <Select
            label={t('storeLabel')}
            value={storeId}
            onChange={(e) => setStoreId(e.target.value)}
            options={stores.map((s) => ({ value: s.id, label: s.name }))}
          />
          <Input
            type="number"
            min={1}
            max={overview?.balance.available ?? 1}
            label={t('amountLabel')}
            value={String(amount)}
            onChange={(e) => setAmount(Math.max(1, Number(e.target.value) || 1))}
          />
          {stores.find((s) => s.id === storeId)?.url ? (
            <a
              href={stores.find((s) => s.id === storeId)!.url!}
              target="_blank"
              rel="noopener noreferrer"
              className="text-sm underline"
            >
              {t('openStore')}
            </a>
          ) : null}
        </div>
      </Modal>
    </PageShell>
  );
}

function PageShell({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="container mx-auto px-4 py-8 max-w-2xl">
      <h1 className="text-2xl font-bold mb-6">{title}</h1>
      {children}
    </div>
  );
}