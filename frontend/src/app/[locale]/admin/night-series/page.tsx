'use client';

import { useEffect, useMemo, useState } from 'react';
import { useTranslations } from 'next-intl';
import { Button, Input, Card, Select, Modal, Checkbox, ConfirmDialog, Badge } from '@/components/ui';
import { cn, formatDate, formatTime } from '@/lib/utils';
import { useAdminOrgScope } from '@/hooks/useAdminOrgScope';
import { AdminPageHeader } from '@/components/admin/AdminPageHeader';
import { OrgScopeEmptyState } from '@/components/admin/OrgScopeEmptyState';
import {
  OccurrenceResourceTree,
  type ResourceBlockTarget,
  type ResourceReopenTarget,
  type VenueTreeNode,
} from '@/components/admin/OccurrenceResourceTree';
import { SeriesLocationTree } from '@/components/admin/SeriesLocationTree';
import { SeriesScheduleOverlapModal } from '@/components/admin/SeriesScheduleOverlapModal';
import { fetchOrgVenueTree } from '@/lib/nights/venueTree';
import {
  parseScheduleConflicts,
  timeInputFromApi,
  toApiTime,
  type SeriesOverlapResolution,
  type SeriesScheduleConflict,
} from '@/lib/nights/seriesScheduleConflict';
import {
  nightsApi,
  NightOccurrence,
  NightOccurrencePlayerVisibility,
  NightResourceBlock,
  NightSeries,
  NightSeriesDeletionPreview,
  NightSeriesFrequency,
} from '@/lib/api';
import { useToast } from '@/contexts/ToastContext';

const WEEKDAYS = [
  { value: '0', label: 'Monday' },
  { value: '1', label: 'Tuesday' },
  { value: '2', label: 'Wednesday' },
  { value: '3', label: 'Thursday' },
  { value: '4', label: 'Friday' },
  { value: '5', label: 'Saturday' },
  { value: '6', label: 'Sunday' },
];

const DAYS_OF_MONTH = Array.from({ length: 31 }, (_, i) => ({
  value: String(i + 1),
  label: String(i + 1),
}));

const HORIZON_OPTIONS = [
  { value: '1', label: '1' },
  { value: '2', label: '2' },
  { value: '3', label: '3' },
  { value: '4', label: '4' },
];

/** Today as YYYY-MM-DD in the browser's timezone. */
function todayIso(): string {
  const d = new Date();
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

function defaultOccursOn(): string {
  const d = new Date();
  d.setDate(d.getDate() + 7);
  return d.toISOString().slice(0, 10);
}

export default function AdminNightSeriesPage() {
  const t = useTranslations('Nights');
  const tNav = useTranslations('SuperAdmin');
  const tCommon = useTranslations('Common');
  const { lockedOrgId, showOrgPicker } = useAdminOrgScope();
  const { showError, showSuccess } = useToast();
  const [startsOn, setStartsOn] = useState(todayIso);
  const [scheduleStartsOn, setScheduleStartsOn] = useState('');
  const [deleteTarget, setDeleteTarget] = useState<{
    series: NightSeries;
    preview: NightSeriesDeletionPreview;
  } | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);
  const [monthlyMode, setMonthlyMode] = useState<'day' | 'nth'>('day');
  const [weekOfMonth, setWeekOfMonth] = useState('1');
  const [occurrencesBySeries, setOccurrencesBySeries] = useState<Record<string, NightOccurrence[]>>({});
  const [blocksByOccurrence, setBlocksByOccurrence] = useState<Record<string, NightResourceBlock[]>>({});
  const [occurrenceAction, setOccurrenceAction] = useState<{
    id: string;
    action: 'cancel' | 'restore';
  } | null>(null);
  const [blockTarget, setBlockTarget] = useState<ResourceBlockTarget | null>(null);
  const [reopenTarget, setReopenTarget] = useState<ResourceReopenTarget | null>(null);
  const [venueTree, setVenueTree] = useState<VenueTreeNode[]>([]);
  const [series, setSeries] = useState<NightSeries[]>([]);
  const [organizationId, setOrganizationId] = useState('');
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [name, setName] = useState('Wednesday RPG');
  const [frequency, setFrequency] = useState<NightSeriesFrequency>('WEEKLY');
  const [weekday, setWeekday] = useState('2');
  const [dayOfMonth, setDayOfMonth] = useState('15');
  const [occursOn, setOccursOn] = useState(defaultOccursOn);
  const [waitlistEnabled, setWaitlistEnabled] = useState(true);
  const [seriesMinAge, setSeriesMinAge] = useState('');
  const [seriesMaxAge, setSeriesMaxAge] = useState('');
  const [createPlayerPaymentsEnabled, setCreatePlayerPaymentsEnabled] = useState(true);
  const [createVisibleCount, setCreateVisibleCount] = useState('1');
  const [seriesVisibleCounts, setSeriesVisibleCounts] = useState<Record<string, string>>({});
  const [seriesPlayerPaymentsEnabled, setSeriesPlayerPaymentsEnabled] = useState<
    Record<string, boolean>
  >({});
  const [savingSeriesId, setSavingSeriesId] = useState<string | null>(null);
  const [expandedSeriesId, setExpandedSeriesId] = useState<string | null>(null);
  const [locationVenueTree, setLocationVenueTree] = useState<VenueTreeNode[]>([]);
  const [venueTreesByOrg, setVenueTreesByOrg] = useState<
    Record<string, VenueTreeNode[]>
  >({});
  const [createLocationMode, setCreateLocationMode] = useState<'all' | 'selected'>('all');
  const [createSelectedTableIds, setCreateSelectedTableIds] = useState<Set<string>>(
    () => new Set()
  );
  const [seriesLocationMode, setSeriesLocationMode] = useState<
    Record<string, 'all' | 'selected'>
  >({});
  const [seriesSelectedTableIds, setSeriesSelectedTableIds] = useState<
    Record<string, Set<string>>
  >({});
  const [createStartTime, setCreateStartTime] = useState('19:00');
  const [createEndTime, setCreateEndTime] = useState('23:00');
  const [existingConflicts, setExistingConflicts] = useState<SeriesScheduleConflict[]>([]);
  const [openSeriesId, setOpenSeriesId] = useState<string | null>(null);
  const [editingScheduleId, setEditingScheduleId] = useState<string | null>(null);
  const [scheduleFrequency, setScheduleFrequency] = useState<NightSeriesFrequency>('WEEKLY');
  const [scheduleWeekday, setScheduleWeekday] = useState('2');
  const [scheduleStartTime, setScheduleStartTime] = useState('19:00');
  const [scheduleEndTime, setScheduleEndTime] = useState('23:00');
  const [overlapUi, setOverlapUi] = useState<{
    conflicts: SeriesScheduleConflict[];
    pending: 'create' | { kind: 'locations' | 'schedule'; seriesId: string };
    step: 'warn' | 'confirm';
    confirmAction: 'close_own' | 'close_other' | null;
    otherSeriesId: string;
    otherSeriesName: string;
  } | null>(null);

  const refreshConflicts = () => {
    if (!organizationId) {
      setExistingConflicts([]);
      return Promise.resolve();
    }
    return nightsApi.listSeriesScheduleConflicts(organizationId).then((r) => {
      if (r.data) setExistingConflicts(r.data.conflicts);
    });
  };

  const load = () =>
    nightsApi.listSeries().then((r) => {
      if (r.data) {
        setSeries(r.data);
        setSeriesVisibleCounts(
          Object.fromEntries(
            r.data.map((s) => [s.id, String(s.visible_occurrence_count ?? 1)])
          )
        );
        setSeriesPlayerPaymentsEnabled(
          Object.fromEntries(
            r.data.map((s) => [s.id, s.player_payments_enabled !== false])
          )
        );
        setSeriesLocationMode(
          Object.fromEntries(
            r.data.map((s) => [
              s.id,
              s.locations_restricted ? 'selected' : 'all',
            ])
          )
        );
        setSeriesSelectedTableIds(
          Object.fromEntries(
            r.data.map((s) => [s.id, new Set(s.room_table_ids ?? [])])
          )
        );
      }
      void refreshConflicts();
    });

  useEffect(() => {
    load();
  }, []);

  useEffect(() => {
    void refreshConflicts();
  }, [organizationId]);

  useEffect(() => {
    if (!lockedOrgId) return;
    setOrganizationId(lockedOrgId);
  }, [lockedOrgId]);

  useEffect(() => {
    if (!organizationId) {
      setLocationVenueTree([]);
      return;
    }
    void fetchOrgVenueTree(organizationId).then((tree) => {
      setLocationVenueTree(tree);
      setVenueTreesByOrg((prev) => ({ ...prev, [organizationId]: tree }));
    });
  }, [organizationId]);

  const visibleSeries = useMemo(() => {
    if (!organizationId) return series;
    return series.filter((s) => s.organization_id === organizationId);
  }, [series, organizationId]);

  useEffect(() => {
    const orgIds = [...new Set(visibleSeries.map((s) => s.organization_id))];
    orgIds.forEach((orgId) => {
      void fetchOrgVenueTree(orgId).then((tree) =>
        setVenueTreesByOrg((prev) => {
          if (prev[orgId]) return prev;
          return { ...prev, [orgId]: tree };
        })
      );
    });
  }, [visibleSeries]);

  const closeModal = () => setShowCreateModal(false);

  const openScheduleEditor = (s: NightSeries) => {
    setEditingScheduleId(s.id);
    setScheduleFrequency(s.frequency);
    setScheduleWeekday(String(s.weekday ?? 2));
    setScheduleStartsOn(s.starts_on ?? '');
    setScheduleStartTime(timeInputFromApi(s.local_start_time));
    setScheduleEndTime(timeInputFromApi(s.local_end_time));
  };

  const closeSeriesEditor = () => {
    setOpenSeriesId(null);
    setEditingScheduleId(null);
  };

  const conflictsForSeries = (seriesId: string) =>
    existingConflicts.filter(
      (c) => c.series_id === seriesId || c.other_series_id === seriesId
    );

  const buildCreatePayload = (resolution?: SeriesOverlapResolution) => ({
    organization_id: organizationId,
    name,
    local_start_time: toApiTime(createStartTime),
    local_end_time: toApiTime(createEndTime),
    frequency,
    weekday:
      frequency === 'WEEKLY' || frequency === 'BIWEEKLY' || (frequency === 'MONTHLY' && monthlyMode === 'nth')
        ? Number(weekday)
        : undefined,
    starts_on: frequency === 'ONCE' ? undefined : startsOn || undefined,
    day_of_month:
      frequency === 'MONTHLY' && monthlyMode === 'day' ? Number(dayOfMonth) : undefined,
    week_of_month:
      frequency === 'MONTHLY' && monthlyMode === 'nth' ? Number(weekOfMonth) : undefined,
    occurs_on: frequency === 'ONCE' ? occursOn : undefined,
    waitlist_enabled: waitlistEnabled,
    visible_occurrence_count: Number(createVisibleCount),
    player_payments_enabled: createPlayerPaymentsEnabled,
    min_age: seriesMinAge !== '' ? Number(seriesMinAge) : undefined,
    max_age: seriesMaxAge !== '' ? Number(seriesMaxAge) : undefined,
    room_table_ids:
      createLocationMode === 'selected' ? Array.from(createSelectedTableIds) : null,
    overlap_resolution: resolution,
  });

  const runCreate = async (resolution?: SeriesOverlapResolution) => {
    if (!organizationId) return;
    if (createLocationMode === 'selected' && createSelectedTableIds.size === 0) {
      showError(t('seriesLocationPickAtLeastOne'));
      return;
    }
    setIsSubmitting(true);
    const res = await nightsApi.createSeries(buildCreatePayload(resolution));
    setIsSubmitting(false);
    if (res.error) {
      const conflicts = parseScheduleConflicts(res.error);
      if (conflicts) {
        setOverlapUi({
          conflicts,
          pending: 'create',
          step: 'warn',
          confirmAction: null,
          otherSeriesId: '',
          otherSeriesName: '',
        });
        return;
      }
      showError(res.error.message);
      return;
    }
    setOverlapUi(null);
    closeModal();
    load();
  };

  const create = () => void runCreate();

  const confirmOverlapSave = async () => {
    if (!overlapUi?.confirmAction || !overlapUi.otherSeriesId) return;
    const resolution: SeriesOverlapResolution = {
      action: overlapUi.confirmAction,
      other_series_id: overlapUi.otherSeriesId,
    };
    if (overlapUi.pending === 'create') {
      await runCreate(resolution);
      return;
    }
    if (overlapUi.pending.kind === 'locations') {
      await executeLocationSave(overlapUi.pending.seriesId, resolution);
      return;
    }
    await executeScheduleSave(overlapUi.pending.seriesId, resolution);
  };

  const executeLocationSave = async (
    seriesId: string,
    resolution?: SeriesOverlapResolution
  ) => {
    const mode = seriesLocationMode[seriesId] ?? 'all';
    const selected = seriesSelectedTableIds[seriesId] ?? new Set<string>();
    if (mode === 'selected' && selected.size === 0) {
      showError(t('seriesLocationPickAtLeastOne'));
      return;
    }
    setSavingSeriesId(seriesId);
    const res = await nightsApi.updateSeries(seriesId, {
      room_table_ids: mode === 'selected' ? Array.from(selected) : null,
      overlap_resolution: resolution,
    });
    setSavingSeriesId(null);
    if (res.error) {
      const conflicts = parseScheduleConflicts(res.error);
      if (conflicts) {
        setOverlapUi({
          conflicts,
          pending: { kind: 'locations', seriesId },
          step: 'warn',
          confirmAction: null,
          otherSeriesId: '',
          otherSeriesName: '',
        });
        return;
      }
      showError(res.error.message);
      return;
    }
    setOverlapUi(null);
    closeSeriesEditor();
    showSuccess(t('seriesLocationsSaved'));
    void load();
  };

  const executeScheduleSave = async (
    seriesId: string,
    resolution?: SeriesOverlapResolution
  ) => {
    setSavingSeriesId(seriesId);
    const res = await nightsApi.updateSeries(seriesId, {
      local_start_time: toApiTime(scheduleStartTime),
      local_end_time: toApiTime(scheduleEndTime),
      frequency: scheduleFrequency,
      starts_on: scheduleStartsOn || undefined,
      weekday:
        scheduleFrequency === 'WEEKLY' || scheduleFrequency === 'BIWEEKLY'
          ? Number(scheduleWeekday)
          : undefined,
      overlap_resolution: resolution,
    });
    setSavingSeriesId(null);
    if (res.error) {
      const conflicts = parseScheduleConflicts(res.error);
      if (conflicts) {
        setOverlapUi({
          conflicts,
          pending: { kind: 'schedule', seriesId },
          step: 'warn',
          confirmAction: null,
          otherSeriesId: '',
          otherSeriesName: '',
        });
        return;
      }
      showError(res.error.message);
      return;
    }
    setOverlapUi(null);
    closeSeriesEditor();
    showSuccess(t('seriesScheduleSaved'));
    void load();
  };

  const changeSeriesVisibleCount = async (seriesId: string, value: string) => {
    const current = seriesVisibleCounts[seriesId] ?? '1';
    if (current === value) return;
    setSeriesVisibleCounts((prev) => ({ ...prev, [seriesId]: value }));
    setSavingSeriesId(seriesId);
    const res = await nightsApi.updateSeries(seriesId, {
      visible_occurrence_count: Number(value),
    });
    setSavingSeriesId(null);
    if (res.error) {
      showError(res.error.message);
      setSeriesVisibleCounts((prev) => ({ ...prev, [seriesId]: current }));
      return;
    }
    showSuccess(t('visibleDatesSaved'));
    void load();
  };

  const saveSeriesLocations = async (seriesId: string) => {
    await executeLocationSave(seriesId);
  };

  const changeSeriesPlayerPayments = async (seriesId: string, enabled: boolean) => {
    const current = seriesPlayerPaymentsEnabled[seriesId] ?? true;
    if (current === enabled) return;
    setSeriesPlayerPaymentsEnabled((prev) => ({ ...prev, [seriesId]: enabled }));
    setSavingSeriesId(seriesId);
    const res = await nightsApi.updateSeries(seriesId, {
      player_payments_enabled: enabled,
    });
    setSavingSeriesId(null);
    if (res.error) {
      showError(res.error.message);
      setSeriesPlayerPaymentsEnabled((prev) => ({ ...prev, [seriesId]: current }));
      return;
    }
    showSuccess(t('playerPaymentsSaved'));
    void load();
  };

  const requestDeleteSeries = async (target: NightSeries) => {
    const res = await nightsApi.previewSeriesDeletion(target.id);
    if (!res.data) {
      showError(res.error?.message ?? '');
      return;
    }
    setDeleteTarget({ series: target, preview: res.data });
  };

  const confirmDeleteSeries = async () => {
    if (!deleteTarget) return;
    setIsDeleting(true);
    const res = await nightsApi.deleteSeries(deleteTarget.series.id);
    setIsDeleting(false);
    setDeleteTarget(null);
    if (res.error) {
      showError(res.error.message);
      return;
    }
    showSuccess(t('seriesDeleted'));
    void load();
  };

  const toggleManageDates = async (seriesId: string) => {
    if (expandedSeriesId === seriesId) {
      setExpandedSeriesId(null);
      return;
    }
    setExpandedSeriesId(seriesId);
    await loadOccurrences(seriesId);
  };

  const loadOccurrences = async (seriesId: string) => {
    const res = await nightsApi.listSeriesOccurrences(seriesId);
    if (res.data) {
      setOccurrencesBySeries((prev) => ({ ...prev, [seriesId]: res.data! }));
      const blockEntries = await Promise.all(
        res.data.map(async (occ) => {
          const blocks = await nightsApi.listResourceBlocks(occ.id);
          return [occ.id, blocks.data ?? []] as const;
        })
      );
      setBlocksByOccurrence((prev) => ({
        ...prev,
        ...Object.fromEntries(blockEntries),
      }));
    }
    const orgId = lockedOrgId || organizationId;
    if (orgId) {
      setVenueTree(await fetchOrgVenueTree(orgId));
    }
  };

  const reloadSeriesOccurrence = async (occurrenceId: string, seriesId: string) => {
    await loadOccurrences(seriesId);
    void occurrenceId;
  };

  const blockConfirmCopy = (target: ResourceBlockTarget) => {
    if (target.kind === 'venue') {
      return { title: t('blockVenueConfirmTitle'), message: t('blockVenueConfirmMessage') };
    }
    if (target.kind === 'room') {
      return {
        title: t('blockRoomConfirmTitle', { name: target.label }),
        message: t('blockRoomConfirmMessage'),
      };
    }
    return {
      title: t('blockTableConfirmTitle', { name: target.label }),
      message: t('blockTableConfirmMessage'),
    };
  };

  const applyResourceBlock = async () => {
    if (!blockTarget) return;
    const { occurrenceId, kind, resourceId } = blockTarget;
    const seriesId = Object.entries(occurrencesBySeries).find(([, rows]) =>
      rows.some((o) => o.id === occurrenceId)
    )?.[0];
    const body =
      kind === 'venue'
        ? { venue_id: resourceId }
        : kind === 'room'
          ? { room_id: resourceId }
          : { room_table_id: resourceId };
    const res = await nightsApi.createResourceBlock(occurrenceId, body);
    setBlockTarget(null);
    if (res.error) {
      showError(res.error.message);
      return;
    }
    showSuccess(t('venueBlocked', { count: res.data?.tables_cancelled ?? 0 }));
    if (seriesId) await reloadSeriesOccurrence(occurrenceId, seriesId);
  };

  const applyResourceReopen = async () => {
    if (!reopenTarget) return;
    const { occurrenceId, blockId } = reopenTarget;
    const seriesId = Object.entries(occurrencesBySeries).find(([, rows]) =>
      rows.some((o) => o.id === occurrenceId)
    )?.[0];
    const res = await nightsApi.deleteResourceBlock(occurrenceId, blockId);
    setReopenTarget(null);
    if (res.error) {
      showError(res.error.message);
      return;
    }
    showSuccess(
      t('venueReopened', {
        tables: res.data?.tables_restored ?? 0,
        bookings: res.data?.restored_booking_count ?? 0,
      })
    );
    if (seriesId) await reloadSeriesOccurrence(occurrenceId, seriesId);
  };

  const setVisibility = async (
    occurrenceId: string,
    player_visibility: NightOccurrencePlayerVisibility
  ) => {
    const seriesId = Object.entries(occurrencesBySeries).find(([, rows]) =>
      rows.some((o) => o.id === occurrenceId)
    )?.[0];
    const res = await nightsApi.updateOccurrencePlayerVisibility(occurrenceId, player_visibility);
    if (res.error) {
      showError(res.error.message);
      return;
    }
    showSuccess(t('visibilityUpdated'));
    if (seriesId && res.data) {
      setOccurrencesBySeries((prev) => ({
        ...prev,
        [seriesId]: (prev[seriesId] ?? []).map((o) =>
          o.id === occurrenceId ? { ...o, ...res.data! } : o
        ),
      }));
    }
  };

  const runOccurrenceAction = async () => {
    if (!occurrenceAction) return;
    const { id, action } = occurrenceAction;
    const res =
      action === 'cancel'
        ? await nightsApi.cancelOccurrence(id)
        : await nightsApi.restoreOccurrence(id);
    setOccurrenceAction(null);
    if (res.error) {
      showError(res.error.message);
      return;
    }
    showSuccess(action === 'cancel' ? t('occurrenceCancelled') : t('occurrenceRestored'));
    const seriesId = Object.entries(occurrencesBySeries).find(([, rows]) =>
      rows.some((o) => o.id === id)
    )?.[0];
    if (seriesId) await loadOccurrences(seriesId);
  };

  const occurrenceVisibilityOptions = useMemo(
    () => [
      { value: 'AUTO', label: t('followSeries') },
      { value: 'OPEN', label: t('showToPlayers') },
      { value: 'HIDDEN', label: t('hideFromPlayers') },
    ],
    [t]
  );

  const occurrenceStatusBadge = (occ: NightOccurrence) => {
    if (occ.status === 'CANCELLED') {
      return <Badge variant="default">{occ.status}</Badge>;
    }
    if (occ.player_visibility === 'HIDDEN') {
      return <Badge variant="default">{t('dateHidden')}</Badge>;
    }
    if (occ.bookable !== false) {
      return <Badge variant="success">{t('dateOpen')}</Badge>;
    }
    return <Badge variant="warning">{t('dateNotOpenYet')}</Badge>;
  };

  return (
    <div className="space-y-4">
      <AdminPageHeader
        title={tNav('nightSeries')}
        actions={
          <Button onClick={() => setShowCreateModal(true)} disabled={!organizationId}>
            {t('createSeries')}
          </Button>
        }
      />

      {showOrgPicker && !organizationId ? <OrgScopeEmptyState /> : null}

      <div className="space-y-3">
        {visibleSeries.map((s) => {
          const isExpanded = expandedSeriesId === s.id;
          const isEditing = openSeriesId === s.id;
          const visibleCount = seriesVisibleCounts[s.id] ?? '1';
          const seriesConflicts = conflictsForSeries(s.id);
          return (
            <Card key={s.id}>
              <Card.Header className="space-y-3">
                <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                  <div className="min-w-0">
                    <Card.Title className="text-base">
                      {s.name}
                      <span className="ml-2 font-normal text-slate-500 dark:text-slate-400">
                        {s.frequency.toLowerCase()}
                        {s.frequency === 'ONCE' && s.occurs_on ? ` · ${formatDate(s.occurs_on)}` : ''}
                        {' · '}
                        {timeInputFromApi(s.local_start_time)}–{timeInputFromApi(s.local_end_time)}
                      </span>
                    </Card.Title>
                    {seriesConflicts.length > 0 ? (
                      <p className="mt-2 text-sm text-amber-800 dark:text-amber-200">
                        {t('seriesOverlapCardWarning', {
                          name:
                            seriesConflicts[0].other_series_name ??
                            seriesConflicts[0].series_name ??
                            '',
                        })}
                      </p>
                    ) : null}
                    {isEditing ? (
                      <Card.Description className="mt-2">{t('visibleDatesHint')}</Card.Description>
                    ) : null}
                  </div>
                  {isEditing ? (
                  <div className="flex flex-col gap-1 sm:items-end shrink-0">
                    <span className="text-xs font-medium text-slate-500 dark:text-slate-400">
                      {t('visibleDatesLabel')}
                    </span>
                    <div
                      className="inline-flex rounded-lg border border-slate-200 dark:border-slate-600 p-0.5"
                      role="group"
                      aria-label={t('visibleDatesLabel')}
                    >
                      {HORIZON_OPTIONS.map((opt) => (
                        <button
                          key={opt.value}
                          type="button"
                          disabled={savingSeriesId === s.id}
                          className={cn(
                            'min-w-9 px-2.5 py-1 text-sm font-medium rounded-md transition-colors',
                            visibleCount === opt.value
                              ? 'bg-ludis-primary text-white shadow-sm'
                              : 'text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800',
                            savingSeriesId === s.id && 'opacity-60'
                          )}
                          onClick={() => void changeSeriesVisibleCount(s.id, opt.value)}
                        >
                          {opt.label}
                        </button>
                      ))}
                    </div>
                  </div>
                  ) : null}
                </div>
                {isEditing ? (
                  <>
                <Checkbox
                  label={t('playerPaymentsEnabled')}
                  checked={seriesPlayerPaymentsEnabled[s.id] ?? s.player_payments_enabled !== false}
                  disabled={savingSeriesId === s.id}
                  onChange={(e) => void changeSeriesPlayerPayments(s.id, e.target.checked)}
                />
                <p className="text-xs text-slate-500 dark:text-slate-400 -mt-2">
                  {t('playerPaymentsHint')}
                </p>
                <div className="space-y-2 rounded-lg border border-slate-200 dark:border-slate-700 p-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="text-sm font-medium text-slate-800 dark:text-slate-200">
                      {t('seriesScheduleLabel')}
                    </p>
                    {editingScheduleId !== s.id ? (
                      <Button type="button" size="sm" variant="ghost" onClick={() => openScheduleEditor(s)}>
                        {t('editSeriesSchedule')}
                      </Button>
                    ) : null}
                  </div>
                  {editingScheduleId === s.id ? (
                    <div className="space-y-2">
                      <Select
                        label={t('frequency')}
                        value={scheduleFrequency}
                        onChange={(e) =>
                          setScheduleFrequency(e.target.value as NightSeriesFrequency)
                        }
                        options={[
                          { value: 'WEEKLY', label: t('frequencyWeekly') },
                          { value: 'BIWEEKLY', label: t('frequencyBiweekly') },
                        ]}
                      />
                      {(scheduleFrequency === 'WEEKLY' || scheduleFrequency === 'BIWEEKLY') && (
                        <Select
                          label={t('weekday')}
                          value={scheduleWeekday}
                          onChange={(e) => setScheduleWeekday(e.target.value)}
                          options={WEEKDAYS}
                        />
                      )}
                      {s.frequency !== 'ONCE' && (
                        <Input
                          id={`series-start-date-${s.id}`}
                          label={t('startDate')}
                          type="date"
                          value={scheduleStartsOn}
                          onChange={(e) => setScheduleStartsOn(e.target.value)}
                        />
                      )}
                      <span className="flex flex-wrap gap-3">
                        <Input
                          label={t('seriesStartTime')}
                          type="time"
                          value={scheduleStartTime}
                          onChange={(e) => setScheduleStartTime(e.target.value)}
                        />
                        <Input
                          label={t('seriesEndTime')}
                          type="time"
                          value={scheduleEndTime}
                          onChange={(e) => setScheduleEndTime(e.target.value)}
                        />
                      </span>
                      <Button
                        type="button"
                        size="sm"
                        disabled={savingSeriesId === s.id}
                        isLoading={savingSeriesId === s.id}
                        onClick={() => void executeScheduleSave(s.id)}
                      >
                        {t('saveSeriesSchedule')}
                      </Button>
                    </div>
                  ) : null}
                </div>
                <div className="space-y-2 rounded-lg border border-slate-200 dark:border-slate-700 p-3">
                  <p className="text-sm font-medium text-slate-800 dark:text-slate-200">
                    {t('seriesLocationsLabel')}
                  </p>
                  <div className="flex flex-wrap gap-3 text-sm">
                    <label className="flex items-center gap-2 cursor-pointer">
                      <input
                        type="radio"
                        name={`series-loc-${s.id}`}
                        checked={(seriesLocationMode[s.id] ?? 'all') === 'all'}
                        onChange={() =>
                          setSeriesLocationMode((prev) => ({ ...prev, [s.id]: 'all' }))
                        }
                      />
                      {t('seriesLocationsAll')}
                    </label>
                    <label className="flex items-center gap-2 cursor-pointer">
                      <input
                        type="radio"
                        name={`series-loc-${s.id}`}
                        checked={seriesLocationMode[s.id] === 'selected'}
                        onChange={() =>
                          setSeriesLocationMode((prev) => ({
                            ...prev,
                            [s.id]: 'selected',
                          }))
                        }
                      />
                      {t('seriesLocationsSelected')}
                    </label>
                  </div>
                  {seriesLocationMode[s.id] === 'selected' ? (
                    <SeriesLocationTree
                      tree={venueTreesByOrg[s.organization_id] ?? []}
                      selectedTableIds={seriesSelectedTableIds[s.id] ?? new Set()}
                      onChange={(next) =>
                        setSeriesSelectedTableIds((prev) => ({
                          ...prev,
                          [s.id]: next,
                        }))
                      }
                    />
                  ) : null}
                  <Button
                    type="button"
                    size="sm"
                    variant="secondary"
                    disabled={savingSeriesId === s.id}
                    onClick={() => void saveSeriesLocations(s.id)}
                  >
                    {tCommon('save')}
                  </Button>
                </div>
                  </>
                ) : null}
                <Button
                  type="button"
                  size="sm"
                  variant="secondary"
                  className="mr-2"
                  onClick={() => (isEditing ? closeSeriesEditor() : setOpenSeriesId(s.id))}
                >
                  {isEditing ? t('closeSeriesEditor') : t('editSeries')}
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="secondary"
                  onClick={() => void toggleManageDates(s.id)}
                >
                  {isExpanded ? t('hideDates') : t('manageDates')}
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="danger"
                  className="ml-2"
                  onClick={() => void requestDeleteSeries(s)}
                >
                  {t('deleteSeries')}
                </Button>
              </Card.Header>
              {isExpanded && occurrencesBySeries[s.id]?.length ? (
                <Card.Content className="pt-0 space-y-3 border-t border-slate-200 dark:border-slate-700">
                  {occurrencesBySeries[s.id].map((occ) => (
                    <div
                      key={occ.id}
                      className="rounded-md bg-slate-50 dark:bg-slate-900/50 px-3 py-3 space-y-3 text-sm text-slate-700 dark:text-slate-200"
                    >
                      <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
                        <div className="flex flex-wrap items-center gap-2 font-medium text-slate-900 dark:text-white">
                          {formatDate(occ.starts_at, occ.organization_timezone)} ·{' '}
                          {formatTime(occ.starts_at, occ.organization_timezone)}
                          {occurrenceStatusBadge(occ)}
                        </div>
                        {occ.status === 'SCHEDULED' ? (
                          <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:gap-3 w-full lg:w-auto lg:max-w-md">
                            <div className="flex-1 min-w-[12rem]">
                              <Select
                                id={`occurrence-visibility-${occ.id}`}
                                name={`occurrence-visibility-${occ.id}`}
                                label={t('dateVisibilityLabel')}
                                value={occ.player_visibility ?? 'AUTO'}
                                onChange={(e) =>
                                  void setVisibility(
                                    occ.id,
                                    e.target.value as NightOccurrencePlayerVisibility
                                  )
                                }
                                options={occurrenceVisibilityOptions}
                              />
                            </div>
                            <Button
                              type="button"
                              size="sm"
                              variant="ghost"
                              className="shrink-0"
                              onClick={() => setOccurrenceAction({ id: occ.id, action: 'cancel' })}
                            >
                              {t('cancelDate')}
                            </Button>
                          </div>
                        ) : (
                          <Button
                            type="button"
                            size="sm"
                            variant="ghost"
                            className="self-start"
                            onClick={() => setOccurrenceAction({ id: occ.id, action: 'restore' })}
                          >
                            {t('restoreDate')}
                          </Button>
                        )}
                      </div>
                      {occ.status === 'SCHEDULED' && venueTree.length > 0 ? (
                        <OccurrenceResourceTree
                          occurrenceId={occ.id}
                          venueTree={venueTree}
                          blocks={blocksByOccurrence[occ.id]}
                          onRequestBlock={setBlockTarget}
                          onRequestReopen={setReopenTarget}
                        />
                      ) : null}
                    </div>
                  ))}
                </Card.Content>
              ) : null}
            </Card>
          );
        })}
      </div>

      <ConfirmDialog
        isOpen={blockTarget !== null}
        title={blockTarget ? blockConfirmCopy(blockTarget).title : ''}
        message={blockTarget ? blockConfirmCopy(blockTarget).message : ''}
        confirmLabel={tCommon('confirm')}
        cancelLabel={tCommon('cancel')}
        variant="warning"
        onConfirm={() => void applyResourceBlock()}
        onClose={() => setBlockTarget(null)}
      />

      <ConfirmDialog
        isOpen={reopenTarget !== null}
        title={
          reopenTarget
            ? t('reopenResourceConfirmTitle', { name: reopenTarget.label })
            : ''
        }
        message={t('reopenVenueConfirmMessage')}
        confirmLabel={tCommon('confirm')}
        cancelLabel={tCommon('cancel')}
        variant="warning"
        onConfirm={() => void applyResourceReopen()}
        onClose={() => setReopenTarget(null)}
      />

      <ConfirmDialog
        isOpen={occurrenceAction !== null}
        title={occurrenceAction?.action === 'cancel' ? t('cancelDateConfirmTitle') : t('restoreDateConfirmTitle')}
        message={
          occurrenceAction?.action === 'cancel'
            ? t('cancelDateConfirmMessage')
            : t('restoreDateConfirmMessage')
        }
        confirmLabel={tCommon('confirm')}
        cancelLabel={tCommon('cancel')}
        onConfirm={() => void runOccurrenceAction()}
        onClose={() => setOccurrenceAction(null)}
      />

      <ConfirmDialog
        isOpen={deleteTarget !== null}
        title={t('deleteSeriesConfirmTitle', { name: deleteTarget?.series.name ?? '' })}
        message={
          deleteTarget?.preview.permanent
            ? t('deleteSeriesConfirmUnused')
            : t('deleteSeriesConfirmUsed', {
                tables: deleteTarget?.preview.upcoming_table_count ?? 0,
                bookings: deleteTarget?.preview.upcoming_booking_count ?? 0,
              })
        }
        confirmLabel={tCommon('delete')}
        cancelLabel={tCommon('cancel')}
        variant="danger"
        isLoading={isDeleting}
        onConfirm={() => void confirmDeleteSeries()}
        onClose={() => setDeleteTarget(null)}
      />

      <Modal
        isOpen={showCreateModal}
        onClose={closeModal}
        title={t('createSeries')}
        footer={
          <div className="flex justify-end gap-3">
            <Button type="button" variant="ghost" onClick={closeModal} disabled={isSubmitting}>
              {tCommon('cancel')}
            </Button>
            <Button
              type="button"
              onClick={create}
              disabled={!organizationId || isSubmitting}
              isLoading={isSubmitting}
            >
              {tCommon('save')}
            </Button>
          </div>
        }
      >
        <div className="space-y-3">
          <Input label="Name" value={name} onChange={(e) => setName(e.target.value)} />
          <div className="space-y-1">
            <span className="text-sm font-medium text-slate-600 dark:text-slate-300">
              {t('visibleDatesLabel')}
            </span>
            <p className="text-xs text-slate-500 dark:text-slate-400">{t('visibleDatesHint')}</p>
            <div
              className="inline-flex rounded-lg border border-slate-200 dark:border-slate-600 p-0.5 mt-2"
              role="group"
              aria-label={t('visibleDatesLabel')}
            >
              {HORIZON_OPTIONS.map((opt) => (
                <button
                  key={opt.value}
                  type="button"
                  className={cn(
                    'min-w-9 px-2.5 py-1 text-sm font-medium rounded-md transition-colors',
                    createVisibleCount === opt.value
                      ? 'bg-ludis-primary text-white shadow-sm'
                      : 'text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800'
                  )}
                  onClick={() => setCreateVisibleCount(opt.value)}
                >
                  {opt.label}
                </button>
              ))}
            </div>
          </div>
          <Select
            label={t('frequency')}
            value={frequency}
            onChange={(e) => setFrequency(e.target.value as NightSeriesFrequency)}
            options={[
              { value: 'WEEKLY', label: t('frequencyWeekly') },
              { value: 'BIWEEKLY', label: t('frequencyBiweekly') },
              { value: 'MONTHLY', label: t('frequencyMonthly') },
              { value: 'ONCE', label: t('frequencyOnce') },
            ]}
          />
          {(frequency === 'WEEKLY' || frequency === 'BIWEEKLY') && (
            <Select
              label={t('weekday')}
              value={weekday}
              onChange={(e) => setWeekday(e.target.value)}
              options={WEEKDAYS}
            />
          )}
          {frequency === 'MONTHLY' && (
            <>
              <Select
                label={t('monthlyMode')}
                value={monthlyMode}
                onChange={(e) => setMonthlyMode(e.target.value as 'day' | 'nth')}
                options={[
                  { value: 'day', label: t('monthlyByDay') },
                  { value: 'nth', label: t('monthlyByWeekday') },
                ]}
              />
              {monthlyMode === 'day' ? (
                <Select
                  label={t('dayOfMonth')}
                  value={dayOfMonth}
                  onChange={(e) => setDayOfMonth(e.target.value)}
                  options={DAYS_OF_MONTH}
                />
              ) : (
                <>
                  <Select
                    label={t('weekday')}
                    value={weekday}
                    onChange={(e) => setWeekday(e.target.value)}
                    options={WEEKDAYS}
                  />
                  <Select
                    label={t('weekOfMonth')}
                    value={weekOfMonth}
                    onChange={(e) => setWeekOfMonth(e.target.value)}
                    options={[
                      { value: '1', label: t('weekFirst') },
                      { value: '2', label: t('weekSecond') },
                      { value: '3', label: t('weekThird') },
                      { value: '4', label: t('weekFourth') },
                      { value: '-1', label: t('weekLast') },
                    ]}
                  />
                </>
              )}
            </>
          )}
          {frequency === 'ONCE' && (
            <Input
              label={t('occursOn')}
              type="date"
              value={occursOn}
              onChange={(e) => setOccursOn(e.target.value)}
            />
          )}
          {frequency !== 'ONCE' && (
            <Input
              id="create-series-start-date"
              label={t('startDate')}
              type="date"
              value={startsOn}
              onChange={(e) => setStartsOn(e.target.value)}
            />
          )}
          <div className="flex flex-wrap gap-3">
            <Input
              label={t('seriesStartTime')}
              type="time"
              value={createStartTime}
              onChange={(e) => setCreateStartTime(e.target.value)}
            />
            <Input
              label={t('seriesEndTime')}
              type="time"
              value={createEndTime}
              onChange={(e) => setCreateEndTime(e.target.value)}
            />
          </div>
          <Input
            label={t('seriesMinAge')}
            type="number"
            min={0}
            max={99}
            value={seriesMinAge}
            onChange={(e) => setSeriesMinAge(e.target.value)}
          />
          <Input
            label={t('seriesMaxAge')}
            type="number"
            min={0}
            max={99}
            value={seriesMaxAge}
            onChange={(e) => setSeriesMaxAge(e.target.value)}
          />
          <Checkbox
            label={t('waitlistEnabled')}
            checked={waitlistEnabled}
            onChange={(e) => setWaitlistEnabled(e.target.checked)}
          />
          <Checkbox
            label={t('playerPaymentsEnabled')}
            checked={createPlayerPaymentsEnabled}
            onChange={(e) => setCreatePlayerPaymentsEnabled(e.target.checked)}
          />
          <p className="text-xs text-slate-500 dark:text-slate-400 -mt-2">
            {t('playerPaymentsHint')}
          </p>
          <div className="space-y-2 border-t border-slate-200 dark:border-slate-700 pt-3">
            <p className="text-sm font-medium text-slate-800 dark:text-slate-200">
              {t('seriesLocationsLabel')}
            </p>
            <div className="flex flex-wrap gap-3 text-sm">
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="radio"
                  name="create-series-loc"
                  checked={createLocationMode === 'all'}
                  onChange={() => setCreateLocationMode('all')}
                />
                {t('seriesLocationsAll')}
              </label>
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="radio"
                  name="create-series-loc"
                  checked={createLocationMode === 'selected'}
                  onChange={() => setCreateLocationMode('selected')}
                />
                {t('seriesLocationsSelected')}
              </label>
            </div>
            {createLocationMode === 'selected' ? (
              <SeriesLocationTree
                tree={locationVenueTree}
                selectedTableIds={createSelectedTableIds}
                onChange={setCreateSelectedTableIds}
              />
            ) : null}
          </div>
        </div>
      </Modal>

      <SeriesScheduleOverlapModal
        isOpen={overlapUi !== null}
        conflicts={overlapUi?.conflicts ?? []}
        step={overlapUi?.step ?? 'warn'}
        confirmAction={overlapUi?.confirmAction ?? null}
        otherSeriesName={overlapUi?.otherSeriesName ?? ''}
        sessionsToCancel={
          overlapUi?.confirmAction && overlapUi.otherSeriesId
            ? (overlapUi.conflicts.find((c) => c.other_series_id === overlapUi.otherSeriesId)?.[
                overlapUi.confirmAction === 'close_own'
                  ? 'sessions_cancelled_if_close_own'
                  : 'sessions_cancelled_if_close_other'
              ] ?? [])
            : []
        }
        isSubmitting={isSubmitting || savingSeriesId !== null}
        onClose={() => setOverlapUi(null)}
        onChangeSchedule={() => {
          setOverlapUi(null);
          if (overlapUi?.pending === 'create') {
            setShowCreateModal(true);
          }
        }}
        onChooseCloseOwn={(otherSeriesId, otherSeriesName) =>
          setOverlapUi((prev) =>
            prev
              ? {
                  ...prev,
                  step: 'confirm',
                  confirmAction: 'close_own',
                  otherSeriesId,
                  otherSeriesName,
                }
              : prev
          )
        }
        onChooseCloseOther={(otherSeriesId, otherSeriesName) =>
          setOverlapUi((prev) =>
            prev
              ? {
                  ...prev,
                  step: 'confirm',
                  confirmAction: 'close_other',
                  otherSeriesId,
                  otherSeriesName,
                }
              : prev
          )
        }
        onConfirm={() => void confirmOverlapSave()}
        onBack={() =>
          setOverlapUi((prev) =>
            prev
              ? {
                  ...prev,
                  step: 'warn',
                  confirmAction: null,
                  otherSeriesId: '',
                  otherSeriesName: '',
                }
              : prev
          )
        }
      />
    </div>
  );
}