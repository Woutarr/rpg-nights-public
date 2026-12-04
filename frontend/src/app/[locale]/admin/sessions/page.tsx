'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import { useTranslations } from 'next-intl';
import { Link } from '@/i18n/routing';
import { nightsApi, type NightHistoryAdminRow, type NightHistoryDetail } from '@/lib/api/endpoints/nights';
import { OrganizationSummary } from '@/lib/api';
import { organizationsApi } from '@/lib/api/endpoints/organizations';
import { Card, Input, Select, Button, Badge, ConfirmDialog } from '@/components/ui';
import { DataGrid, type DataGridColumn } from '@/components/ui/DataGrid';
import { useAdminOrgScope } from '@/hooks/useAdminOrgScope';
import { AdminPageHeader } from '@/components/admin/AdminPageHeader';
import { FilterBar, FilterField } from '@/components/admin/FilterBar';
import { AdminSessionStatusPill } from '@/components/admin/AdminSessionStatusPill';
import {
  ADMIN_SESSION_ATTENTION_PRESETS,
  ADMIN_TABLE_STATUS_FILTER_VALUES,
  STATUS_CHANGE_HINT_TARGETS,
  statusBadgeVariant,
} from '@/lib/adminSessionStatus';
import { SessionHistoryDetail } from '@/components/nights/SessionHistoryDetail';
import { formatDate, formatTime } from '@/lib/utils';
import { useToast } from '@/contexts/ToastContext';
import {
  paymentItemFromSettlement,
  settlementFromFlags,
  type BookingSettlement,
} from '@/lib/bookingSettlement';

function buildPayments(detail: NightHistoryDetail) {
  return detail.confirmed_players
    .filter((p) => p.booking_id)
    .map((p) =>
      paymentItemFromSettlement(
        p.booking_id as string,
        settlementFromFlags(p.paid, p.no_show)
      )
    );
}

export default function AdminSessionsPage() {
  const t = useTranslations('SuperAdmin.sessions');
  const tc = useTranslations('Common');
  const { isSuperAdmin, showOrgPicker, activeOrganizationId } = useAdminOrgScope();
  const { showSuccess } = useToast();

  const [rows, setRows] = useState<NightHistoryAdminRow[]>([]);
  const [total, setTotal] = useState(0);
  const [skip, setSkip] = useState(0);
  const [pageSize, setPageSize] = useState(50);
  const [sort, setSort] = useState('-starts_at');
  const [organizations, setOrganizations] = useState<OrganizationSummary[]>([]);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [orgFilter, setOrgFilter] = useState('');
  const [attention, setAttention] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [detailId, setDetailId] = useState<string | null>(null);
  const [selectedRow, setSelectedRow] = useState<NightHistoryAdminRow | null>(null);
  const [currentDetail, setCurrentDetail] = useState<NightHistoryDetail | null>(null);
  const [detailReloadKey, setDetailReloadKey] = useState(0);
  const [detailActionError, setDetailActionError] = useState<string | null>(null);
  const [paymentBusy, setPaymentBusy] = useState(false);
  const [actionLoading, setActionLoading] = useState(false);
  const [statusChangeTarget, setStatusChangeTarget] = useState<string | null>(null);
  const [removeConfirmBookingId, setRemoveConfirmBookingId] = useState<string | null>(null);
  const [downloading, setDownloading] = useState(false);

  useEffect(() => {
    if (isSuperAdmin) {
      organizationsApi.listAdmin().then((r) => r.data && setOrganizations(r.data));
    }
  }, [isSuperAdmin]);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    const orgId = showOrgPicker ? orgFilter || undefined : activeOrganizationId || undefined;
    const res = await nightsApi.listAdminHistory({
      search: search || undefined,
      status: statusFilter || undefined,
      attention: attention || undefined,
      organization_id: orgId,
      date_from: dateFrom ? `${dateFrom}T00:00:00Z` : undefined,
      date_to: dateTo ? `${dateTo}T23:59:59Z` : undefined,
      skip,
      limit: pageSize,
      sort,
    });
    if (res.error) setError(res.error.message);
    else if (res.data) {
      setRows(res.data.items);
      setTotal(res.data.total);
    }
    setLoading(false);
  }, [
    search,
    statusFilter,
    orgFilter,
    attention,
    dateFrom,
    dateTo,
    skip,
    pageSize,
    sort,
    showOrgPicker,
    activeOrganizationId,
  ]);

  useEffect(() => {
    load();
  }, [load]);

  const orgOptions = useMemo(
    () => [
      { value: '', label: t('allOrganizations') },
      ...organizations.map((o) => ({ value: o.id, label: o.name })),
    ],
    [organizations, t]
  );

  const refreshDetailAndList = () => {
    setDetailReloadKey((k) => k + 1);
    void load();
  };

  const isUpcomingPublished = (row: NightHistoryAdminRow) =>
    row.status === 'PUBLISHED' &&
    row.occurrence_starts_at &&
    new Date(row.occurrence_starts_at).getTime() > Date.now();

  const handlePaymentChange = async (
    bookingId: string,
    settlement: BookingSettlement
  ) => {
    if (!detailId || !currentDetail) return;
    setPaymentBusy(true);
    setDetailActionError(null);
    const patch = paymentItemFromSettlement(bookingId, settlement);
    const payments = buildPayments(currentDetail).map((p) =>
      p.booking_id === bookingId ? patch : p
    );
    const res = await nightsApi.updateAdminTablePayments(detailId, payments);
    setPaymentBusy(false);
    if (res.error) {
      setDetailActionError(res.error.message);
      return;
    }
    const paidCount = payments.filter((p) => p.paid).length;
    const nextStatus = res.data?.status ?? currentDetail.status;
    setCurrentDetail({
      ...currentDetail,
      status: nextStatus,
      confirmed_players: currentDetail.confirmed_players.map((p) =>
        p.booking_id === bookingId
          ? { ...p, paid: patch.paid, no_show: patch.no_show }
          : p
      ),
    });
    setRows((prev) =>
      prev.map((row) =>
        row.id === detailId
          ? { ...row, paid_count: paidCount, status: nextStatus }
          : row
      )
    );
    setSelectedRow((prev) =>
      prev && prev.id === detailId
        ? { ...prev, paid_count: paidCount, status: nextStatus }
        : prev
    );
  };

  const runStatusChange = async () => {
    if (!detailId || !statusChangeTarget) return;
    setActionLoading(true);
    setDetailActionError(null);
    const res = await nightsApi.setAdminTableStatus(detailId, statusChangeTarget);
    setActionLoading(false);
    const target = statusChangeTarget;
    setStatusChangeTarget(null);
    if (res.error) {
      setDetailActionError(res.error.message);
      return;
    }
    showSuccess(
      t('statusChangeMessage', {
        status: t(`statuses.${target}` as 'statuses.DRAFT'),
      })
    );
    refreshDetailAndList();
  };

  const runRemovePlayer = async () => {
    if (!removeConfirmBookingId) return;
    setPaymentBusy(true);
    setDetailActionError(null);
    const res = await nightsApi.adminRemoveBooking(removeConfirmBookingId);
    setPaymentBusy(false);
    setRemoveConfirmBookingId(null);
    if (res.error) {
      setDetailActionError(res.error.message);
      return;
    }
    refreshDetailAndList();
  };

  const allowRemovePlayer = Boolean(
    selectedRow && currentDetail && isUpcomingPublished(selectedRow)
  );

  const statusChangeHint =
    statusChangeTarget && STATUS_CHANGE_HINT_TARGETS.has(statusChangeTarget)
      ? t(`statusChangeHint.${statusChangeTarget}` as 'statusChangeHint.PUBLISHED')
      : '';

  const columns = useMemo((): DataGridColumn<NightHistoryAdminRow>[] => {
    const cols: DataGridColumn<NightHistoryAdminRow>[] = [
      {
        id: 'date',
        header: t('colNight'),
        sortable: true,
        sortKey: 'starts_at',
        cell: (row) =>
          row.occurrence_starts_at
            ? `${formatDate(row.occurrence_starts_at, row.organization_timezone)} ${formatTime(
                row.occurrence_starts_at,
                row.organization_timezone
              )}`
            : '—',
        mobileLabel: t('colNight'),
      },
    ];
    if (isSuperAdmin) {
      cols.push({
        id: 'org',
        header: t('colOrganization'),
        cell: (row) => row.organization_name,
        hideUntilXl: true,
      });
    }
    cols.push(
      {
        id: 'title',
        header: t('colTitle'),
        sortable: true,
        sortKey: 'title',
        cell: (row) => row.title,
        className: 'max-w-[10rem] xl:max-w-[14rem] truncate',
      },
      {
        id: 'host',
        header: t('colHost'),
        cell: (row) => row.host_name,
        hideOnMobile: true,
        hideUntilXl: true,
      },
      {
        id: 'status',
        header: t('colStatus'),
        cell: (row) => (
          <Badge size="sm" variant={statusBadgeVariant(row.status)}>
            {t(`statuses.${row.status}` as 'statuses.DRAFT')}
          </Badge>
        ),
        hideOnMobile: true,
      },
      {
        id: 'system',
        header: t('colSystem'),
        cell: (row) => row.game_system_name ?? '—',
        hideOnMobile: true,
        hideUntilXl: true,
      },
      {
        id: 'venue',
        header: t('colVenue'),
        cell: (row) => row.venue_path ?? '—',
        hideOnMobile: true,
        hideUntilXl: true,
      },
      {
        id: 'paid',
        header: t('colPaid'),
        cell: (row) =>
          row.player_payments_enabled === false
            ? '—'
            : `${row.paid_count}/${row.confirmed_count}`,
        hideOnMobile: true,
      }
    );
    return cols;
  }, [isSuperAdmin, t]);

  const detailPaymentsEnabled =
    selectedRow?.player_payments_enabled !== false &&
    currentDetail?.player_payments_enabled !== false;

  const actionsFooter =
    detailId ? (
      <div className="space-y-3">
        {detailActionError && (
          <p className="text-sm text-red-600 dark:text-red-400">{detailActionError}</p>
        )}
        <Link
          href={`/nights/tables/${detailId}`}
          className="text-sm text-ludis-primary hover:underline inline-block"
        >
          {t('viewPublicTable')}
        </Link>
      </div>
    ) : null;

  const downloadCsv = async () => {
    setDownloading(true);
    try {
      const orgId = showOrgPicker ? orgFilter || undefined : activeOrganizationId || undefined;
      await nightsApi.downloadAdminHistoryCsv({
        search: search || undefined,
        status: statusFilter || undefined,
        attention: attention || undefined,
        organization_id: orgId,
        date_from: dateFrom ? `${dateFrom}T00:00:00Z` : undefined,
        date_to: dateTo ? `${dateTo}T23:59:59Z` : undefined,
        sort,
      });
    } finally {
      setDownloading(false);
    }
  };

  return (
    <div className="space-y-6">
      <AdminPageHeader
        title={t('title')}
        description={t('description')}
        actions={
          <Button
            type="button"
            variant="secondary"
            size="sm"
            disabled={downloading}
            onClick={() => void downloadCsv()}
          >
            {t('downloadCsv')}
          </Button>
        }
      />

      <Card className="p-4">
        <FilterBar>
          <FilterField size="search">
            <Input
              label={t('search')}
              placeholder={t('searchPlaceholder')}
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setSkip(0);
              }}
            />
          </FilterField>
          <FilterField size="select">
            <Select
              id="admin-sessions-status-filter"
              label={t('status')}
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value);
                if (e.target.value) setAttention('');
                setSkip(0);
              }}
              options={ADMIN_TABLE_STATUS_FILTER_VALUES.map((s) => ({
                value: s,
                label: s ? t(`statuses.${s}` as 'statuses.DRAFT') : t('allStatuses'),
              }))}
            />
          </FilterField>
          {showOrgPicker && (
            <FilterField size="select">
              <Select
                id="admin-sessions-organization-filter"
                label={t('organization')}
                value={orgFilter}
                onChange={(e) => {
                  setOrgFilter(e.target.value);
                  setSkip(0);
                }}
                options={orgOptions}
              />
            </FilterField>
          )}
          <FilterField size="select" className="sm:max-w-[14rem]">
            <Select
              id="admin-sessions-preset-filter"
              label={t('presetFilter')}
              value={attention}
              onChange={(e) => {
                setAttention(e.target.value);
                if (e.target.value) setStatusFilter('');
                setSkip(0);
              }}
              options={ADMIN_SESSION_ATTENTION_PRESETS.map((preset) => ({
                value: preset,
                label:
                  preset === ''
                    ? t('presetAll')
                    : preset === 'unpaid'
                      ? t('presetPaymentsOpen')
                      : t('presetNightInProgress'),
              }))}
            />
          </FilterField>
          <FilterField size="date">
            <Input
              type="date"
              label={t('dateFrom')}
              value={dateFrom}
              onChange={(e) => {
                setDateFrom(e.target.value);
                setSkip(0);
              }}
            />
          </FilterField>
          <FilterField size="date">
            <Input
              type="date"
              label={t('dateTo')}
              value={dateTo}
              onChange={(e) => {
                setDateTo(e.target.value);
                setSkip(0);
              }}
            />
          </FilterField>
        </FilterBar>
      </Card>

      {error && <p className="text-red-600 text-sm">{error}</p>}
      {loading && <p className="text-slate-600">{tc('loading')}</p>}

      <div className="grid gap-4 min-w-0 xl:grid-cols-[minmax(0,1fr)_minmax(20rem,28rem)] xl:items-start">
        <DataGrid
          rows={rows}
          columns={columns}
          rowKey={(r) => r.id}
          sort={sort}
          onSortChange={(s) => {
            setSort(s);
            setSkip(0);
          }}
          total={total}
          skip={skip}
          pageSize={pageSize}
          onPageChange={setSkip}
          onPageSizeChange={(size) => {
            setPageSize(size);
            setSkip(0);
          }}
          onRowClick={(row) => {
            setDetailActionError(null);
            if (detailId === row.id) {
              setDetailId(null);
              setSelectedRow(null);
              setCurrentDetail(null);
            } else {
              setDetailId(row.id);
              setSelectedRow(row);
            }
          }}
          selectedKey={detailId}
          emptyMessage={t('empty')}
          previousLabel={tc('previous')}
          nextLabel={tc('next')}
          pageSummary={(from, to, tot) => t('pageSummary', { from, to, total: tot })}
        />
        <SessionHistoryDetail
          nightTableId={detailId}
          variant="admin"
          paymentMode={detailPaymentsEnabled ? 'edit' : 'off'}
          paymentBusy={paymentBusy}
          allowRemovePlayer={allowRemovePlayer}
          onPaymentChange={handlePaymentChange}
          onRemovePlayer={(bookingId) => setRemoveConfirmBookingId(bookingId)}
          onDetailLoaded={setCurrentDetail}
          onDetailError={setDetailActionError}
          reloadKey={detailReloadKey}
          detailOverride={currentDetail}
          actionsFooter={actionsFooter}
          statusControl={
            currentDetail ? (
              <AdminSessionStatusPill
                status={currentDetail.status}
                statusBeforeCancel={currentDetail.status_before_cancel}
                canRestore={currentDetail.can_restore}
                disabled={actionLoading}
                onSelectTarget={setStatusChangeTarget}
              />
            ) : null
          }
        />
      </div>

      <ConfirmDialog
        isOpen={statusChangeTarget !== null}
        title={t('statusChangeTitle')}
        message={
          statusChangeTarget ? (
            <span>
              {t('statusChangeMessage', {
                status: t(`statuses.${statusChangeTarget}` as 'statuses.DRAFT'),
              })}
              {statusChangeHint ? (
                <>
                  <br />
                  <span className="text-slate-600 dark:text-slate-300">{statusChangeHint}</span>
                </>
              ) : null}
            </span>
          ) : (
            ''
          )
        }
        confirmLabel={tc('confirm')}
        cancelLabel={tc('cancel')}
        variant={statusChangeTarget === 'CANCELLED' ? 'danger' : 'default'}
        isLoading={actionLoading}
        onConfirm={() => void runStatusChange()}
        onClose={() => setStatusChangeTarget(null)}
      />

      <ConfirmDialog
        isOpen={removeConfirmBookingId !== null}
        title={t('rosterPanelTitle', { title: selectedRow?.title ?? '' })}
        message={t('confirmRemovePlayer')}
        confirmLabel={tc('confirm')}
        cancelLabel={tc('cancel')}
        variant="danger"
        isLoading={paymentBusy}
        onConfirm={() => void runRemovePlayer()}
        onClose={() => setRemoveConfirmBookingId(null)}
      />
    </div>
  );
}