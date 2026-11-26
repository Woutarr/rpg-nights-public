'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import { useTranslations, useLocale } from 'next-intl';
import { Link } from '@/i18n/routing';
import {
  nightsApi,
  NightTableAdminBooking,
  NightTableAdminRow,
  OrganizationSummary,
} from '@/lib/api';
import { organizationsApi } from '@/lib/api/endpoints/organizations';
import { Card, Input, Select, Button, Badge, Checkbox } from '@/components/ui';
import { useAdminOrgScope } from '@/hooks/useAdminOrgScope';
import { formatDate, formatTime } from '@/lib/utils';

const STATUS_OPTIONS = [
  '',
  'DRAFT',
  'PUBLISHED',
  'SESSION_COMPLETED',
  'COMPLETED',
  'CANCELLED',
  'ARCHIVED',
];

export default function AdminSessionsPage() {
  const t = useTranslations('SuperAdmin.sessions');
  const tc = useTranslations('Common');
  const locale = useLocale();
  const { isSuperAdmin, showOrgPicker, activeOrganizationId } = useAdminOrgScope();

  const [rows, setRows] = useState<NightTableAdminRow[]>([]);
  const [organizations, setOrganizations] = useState<OrganizationSummary[]>([]);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [orgFilter, setOrgFilter] = useState('');
  const [attention, setAttention] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [closeTarget, setCloseTarget] = useState<NightTableAdminRow | null>(null);
  const [closeBookings, setCloseBookings] = useState<NightTableAdminBooking[]>([]);
  const [closeLoading, setCloseLoading] = useState(false);
  const [orgTimezone, setOrgTimezone] = useState<string | undefined>();

  useEffect(() => {
    const scopedOrgId = orgFilter || activeOrganizationId;
    if (!scopedOrgId) {
      setOrgTimezone(undefined);
      return;
    }
    organizationsApi.listAdmin().then((res) => {
      const org = res.data?.find((o) => o.id === scopedOrgId);
      setOrgTimezone(org?.timezone);
    });
  }, [orgFilter, activeOrganizationId]);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    const res = await nightsApi.listAdminTables({
      search: search || undefined,
      status: statusFilter || undefined,
      organization_id: showOrgPicker
        ? orgFilter || undefined
        : activeOrganizationId || undefined,
      attention: attention || undefined,
    });
    if (res.error) setError(res.error.message);
    else if (res.data) setRows(res.data.items);
    setLoading(false);
  }, [search, statusFilter, orgFilter, attention, showOrgPicker, activeOrganizationId]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    if (isSuperAdmin) {
      organizationsApi.listAdmin().then((r) => r.data && setOrganizations(r.data));
    }
  }, [isSuperAdmin]);

  const orgOptions = useMemo(
    () => [
      { value: '', label: t('allOrganizations') },
      ...organizations.map((o) => ({ value: o.id, label: o.name })),
    ],
    [organizations, t]
  );

  const openClosePanel = async (row: NightTableAdminRow) => {
    setCloseTarget(row);
    setCloseBookings([]);
    const res = await nightsApi.listAdminTableBookings(row.id);
    if (res.data) {
      setCloseBookings(
        res.data.map((b) => ({ ...b, paid: b.paid ?? false }))
      );
    }
  };

  const submitClose = async () => {
    if (!closeTarget) return;
    setCloseLoading(true);
    const res = await nightsApi.closeAdminTable(
      closeTarget.id,
      closeBookings.map((b) => ({ booking_id: b.id, paid: b.paid }))
    );
    setCloseLoading(false);
    if (res.error) {
      setError(res.error.message);
      return;
    }
    setCloseTarget(null);
    load();
  };

  const cancelRow = async (row: NightTableAdminRow) => {
    if (!window.confirm(t('confirmCancel'))) return;
    const res = await nightsApi.cancelTable(row.id);
    if (res.error) setError(res.error.message);
    else load();
  };

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-semibold" style={{ color: 'var(--color-text-primary)' }}>
        {t('title')}
      </h2>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Input
          label={t('search')}
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder={t('searchPlaceholder')}
        />
        <Select
          label={t('status')}
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          options={STATUS_OPTIONS.map((s) => ({
            value: s,
            label: s ? t(`statuses.${s}` as 'statuses.DRAFT') : t('allStatuses'),
          }))}
        />
        {showOrgPicker && (
          <Select
            label={t('organization')}
            value={orgFilter}
            onChange={(e) => setOrgFilter(e.target.value)}
            options={orgOptions}
          />
        )}
        <Select
          label={t('attention')}
          value={attention}
          onChange={(e) => setAttention(e.target.value)}
          options={[
            { value: '', label: t('attentionAll') },
            { value: 'unpaid', label: t('attentionUnpaid') },
            { value: 'started', label: t('attentionStarted') },
            { value: 'cancelled', label: t('attentionCancelled') },
          ]}
        />
      </div>

      <Button onClick={load} variant="secondary">
        {t('applyFilters')}
      </Button>

      {error && <p className="text-red-600 text-sm">{error}</p>}

      {loading ? (
        <p>{tc('loading')}</p>
      ) : (
        <Card className="overflow-x-auto">
          <table className="min-w-full text-sm">
            <thead>
              <tr className="border-b border-slate-200 dark:border-slate-700 text-left">
                <th className="p-3">{t('colTitle')}</th>
                <th className="p-3">{t('colHost')}</th>
                <th className="p-3">{t('colOrganization')}</th>
                <th className="p-3">{t('colNight')}</th>
                <th className="p-3">{t('colStatus')}</th>
                <th className="p-3">{t('colPaid')}</th>
                <th className="p-3">{t('colCredits')}</th>
                <th className="p-3">{t('colActions')}</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.id} className="border-b border-slate-100 dark:border-slate-800">
                  <td className="p-3 font-medium">{row.title}</td>
                  <td className="p-3">{row.host_name}</td>
                  <td className="p-3">{row.organization_name ?? '—'}</td>
                  <td className="p-3">
                    {row.occurrence_starts_at
                      ? `${formatDate(row.occurrence_starts_at, locale, orgTimezone)} · ${formatTime(row.occurrence_starts_at, locale, orgTimezone)}`
                      : '—'}
                  </td>
                  <td className="p-3">
                    <Badge size="sm">{t(`statuses.${row.status}` as 'statuses.DRAFT')}</Badge>
                  </td>
                  <td className="p-3">
                    {row.paid_count}/{row.confirmed_count}
                  </td>
                  <td className="p-3">{row.host_store_credits}</td>
                  <td className="p-3 space-x-2 whitespace-nowrap">
                    <Link href={`/nights/tables/${row.id}`} className="text-ludis-primary hover:underline">
                      {t('open')}
                    </Link>
                    {(row.status === 'DRAFT' || row.status === 'PUBLISHED') && (
                      <button
                        type="button"
                        className="text-red-600 hover:underline"
                        onClick={() => cancelRow(row)}
                      >
                        {t('cancel')}
                      </button>
                    )}
                    {(row.status === 'PUBLISHED' || row.status === 'SESSION_COMPLETED') && (
                      <button
                        type="button"
                        className="text-ludis-primary hover:underline"
                        onClick={() => openClosePanel(row)}
                      >
                        {t('close')}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {rows.length === 0 && <p className="p-4 text-slate-600">{t('empty')}</p>}
        </Card>
      )}

      {closeTarget && (
        <Card className="p-4 space-y-3 border-ludis-primary border-2">
          <h3 className="font-semibold">{t('closePanelTitle', { title: closeTarget.title })}</h3>
          {closeBookings.length === 0 ? (
            <p className="text-sm text-slate-600">{t('noConfirmedPlayers')}</p>
          ) : (
            <ul className="space-y-2">
              {closeBookings.map((b) => (
                <li key={b.id}>
                  <Checkbox
                    label={b.display_name}
                    checked={b.paid}
                    onChange={(e) =>
                      setCloseBookings((prev) =>
                        prev.map((x) =>
                          x.id === b.id ? { ...x, paid: e.target.checked } : x
                        )
                      )
                    }
                  />
                </li>
              ))}
            </ul>
          )}
          <div className="flex gap-2">
            <Button onClick={submitClose} disabled={closeLoading}>
              {t('confirmClose')}
            </Button>
            <Button variant="secondary" onClick={() => setCloseTarget(null)}>
              {tc('cancel')}
            </Button>
          </div>
        </Card>
      )}
    </div>
  );
}
