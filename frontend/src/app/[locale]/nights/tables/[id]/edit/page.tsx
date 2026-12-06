'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { useParams } from 'next/navigation';
import { useLocale, useTranslations } from 'next-intl';
import { Link, useRouter } from '@/i18n/routing';
import { Button, Card, Select } from '@/components/ui';
import { nightsApi, NightOccurrence, NightTable } from '@/lib/api';
import { useAuth } from '@/contexts/AuthContext';
import { useOptionalOrg } from '@/contexts/OrgContext';
import { scopedPath } from '@/lib/orgPaths';
import {
  NightTableFormFields,
  NightTableFormValues,
} from '@/components/nights/NightTableFormFields';
import { VenuePicker } from '@/components/nights/VenuePicker';
import { GmDoubleBookingModal } from '@/components/nights/GmDoubleBookingModal';
import { DraftTableHoldDialog } from '@/components/nights/DraftTableHoldDialog';
import { draftHoldEndsAt } from '@/lib/nights/draftSeatHold';
import { DraftRosterPicker } from '@/components/nights/DraftRosterPicker';
import { isGmScheduleOverlapError } from '@/lib/nights/gmScheduleOverlap';
import { formatDate, formatTime } from '@/lib/utils';
import { NightTableCoverFields } from '@/components/nights/NightTableCoverFields';
import { NightTableCoGmSection } from '@/components/nights/NightTableCoGmSection';
import { mergeSeriesAgeBoundsIntoForm } from '@/lib/nights/seriesAgeForm';
import { clampPlayersToVenueCap } from '@/lib/nights/venuePlayerCap';
import {
  hasFieldErrors,
  mapNightTableApiError,
  type NightTableSessionFieldErrors,
  validateNightTableSession,
} from '@/lib/nights/nightTableFieldErrors';
import { useScrollToFieldErrors } from '@/lib/forms/useScrollToFieldErrors';

export default function EditNightTablePage() {
  const params = useParams();
  const tableId = params.id as string;
  const t = useTranslations('NightTable');
  const tn = useTranslations('Nights');
  const tc = useTranslations('Common');
  const locale = useLocale();
  const router = useRouter();
  const { isAuthenticated, user, isLoading: authLoading } = useAuth();
  const orgSlug = useOptionalOrg()?.slug;
  const scoped = (path: string) => scopedPath(orgSlug, path);
  const occurrenceSectionRef = useRef<HTMLDivElement>(null);
  const [fieldErrors, setFieldErrors] = useState<NightTableSessionFieldErrors>({});

  useScrollToFieldErrors(fieldErrors);

  const clearFieldError = (field: keyof NightTableSessionFieldErrors) => {
    setFieldErrors((prev) => {
      if (!prev[field]) return prev;
      const next = { ...prev };
      delete next[field];
      return next;
    });
  };

  const applyApiError = (apiError: import('@/lib/api/types').ApiError) => {
    const mapped = mapNightTableApiError(apiError, apiError.message || 'Error');
    setFieldErrors(mapped.fieldErrors);
    setFormError(mapped.formError ?? '');
  };

  const [form, setForm] = useState<NightTableFormValues | null>(null);
  const [status, setStatus] = useState('');
  const [organizationId, setOrganizationId] = useState('');
  const [occurrences, setOccurrences] = useState<NightOccurrence[]>([]);
  const [occurrenceId, setOccurrenceId] = useState('');
  const [roomTableId, setRoomTableId] = useState('');
  const [savedRoomTableId, setSavedRoomTableId] = useState('');
  const [loadError, setLoadError] = useState('');
  const [formError, setFormError] = useState('');
  const [loading, setLoading] = useState(true);
  const [overlapModalOpen, setOverlapModalOpen] = useState(false);
  const [holdDialogOpen, setHoldDialogOpen] = useState(false);
  const [holdEndsAt, setHoldEndsAt] = useState<Date | null>(null);
  const [saving, setSaving] = useState(false);
  const [rosterUserIds, setRosterUserIds] = useState<string[]>([]);
  const [tableImageUrl, setTableImageUrl] = useState<string | null>(null);
  const [tableImageExternalUrl, setTableImageExternalUrl] = useState<string | null>(null);
  const [gameSystemImageUrl, setGameSystemImageUrl] = useState<string | null>(null);
  const [tableSnapshot, setTableSnapshot] = useState<NightTable | null>(null);
  const [roomTableMaxPlayers, setRoomTableMaxPlayers] = useState<number | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    const res = await nightsApi.getTable(tableId);
    if (res.error || !res.data) {
      setLoadError(res.error?.message ?? 'Not found');
      setLoading(false);
      return;
    }
    const table = res.data;
    const acceptedCoGm = table.co_gms?.some(
      (c) => c.user_id === user?.id && c.status === 'ACCEPTED'
    );
    if (!user || (table.created_by_user_id !== user.id && !acceptedCoGm)) {
      router.replace(scoped(`/nights/tables/${tableId}`));
      return;
    }
    setStatus(table.status);
    if (table.organization_id) {
      setOrganizationId(table.organization_id);
    }
    if (table.occurrence_id) {
      setOccurrenceId(table.occurrence_id);
    }
    const loadedRoomTableId = table.room_table_id ?? '';
    setRoomTableId(loadedRoomTableId);
    setSavedRoomTableId(loadedRoomTableId);
    setForm({
      title: table.title,
      gameSystemName: table.game_system_name ?? '',
      language: (table.language as 'nl' | 'en') ?? 'nl',
      maxPlayers: table.max_players ?? 5,
      useMinPlayers: table.min_players != null && table.min_players > 0,
      minPlayers: table.min_players ?? '',
      useAgeLimit:
        (table.min_age != null && table.min_age > 0) ||
        (table.max_age != null && table.max_age > 0),
      minAge: table.min_age ?? '',
      useMaxAge: table.max_age != null,
      maxAge: table.max_age ?? '',
      description: table.description ?? '',
    });
    setRosterUserIds(table.draft_roster_user_ids ?? []);
    setTableImageUrl(table.table_image_url ?? null);
    setTableImageExternalUrl(table.table_image_external_url ?? null);
    setGameSystemImageUrl(table.game_system_image_url ?? null);
    setTableSnapshot(table);
    setRoomTableMaxPlayers(table.room_table_max_players ?? null);
    setLoading(false);
  }, [tableId, user, router, orgSlug]);

  useEffect(() => {
    if (authLoading) return;
    if (!isAuthenticated) {
      router.push(orgSlug ? `/${orgSlug}/auth/login` : '/auth/login');
      return;
    }
    load();
  }, [authLoading, isAuthenticated, load, router, orgSlug]);

  useEffect(() => {
    if (status !== 'DRAFT' || !organizationId) return;
    nightsApi.listOpenOccurrences(organizationId).then((res) => {
      if (res.data?.length) {
        setOccurrences(res.data);
        setOccurrenceId((current) =>
          current && res.data!.some((o) => o.id === current)
            ? current
            : res.data![0].id
        );
      } else {
        setOccurrences([]);
      }
    });
  }, [status, organizationId]);

  const selectedOcc = occurrences.find((o) => o.id === occurrenceId);

  useEffect(() => {
    if (status !== 'DRAFT' || !selectedOcc) return;
    setForm((prev) =>
      prev
        ? mergeSeriesAgeBoundsIntoForm(prev, {
            seriesMinAge: selectedOcc.series_min_age,
            seriesMaxAge: selectedOcc.series_max_age,
          })
        : prev
    );
  }, [
    status,
    occurrenceId,
    selectedOcc?.series_min_age,
    selectedOcc?.series_max_age,
  ]);

  const patchPayload = () => {
    const base = {
      title: form!.title,
      game_system_name: form!.gameSystemName || undefined,
      description: form!.description || undefined,
      language: form!.language,
      max_players: form!.maxPlayers,
      min_players:
        form!.useMinPlayers && form!.minPlayers !== '' ? form!.minPlayers : null,
      min_age: form!.useAgeLimit && form!.minAge !== '' ? form!.minAge : null,
      max_age: form!.useMaxAge && form!.maxAge !== '' ? form!.maxAge : null,
    };
    if (status !== 'DRAFT') {
      return base;
    }
    return {
      ...base,
      ...(occurrenceId ? { occurrence_id: occurrenceId } : {}),
      ...(roomTableId ? { room_table_id: roomTableId } : {}),
      draft_roster_user_ids: rosterUserIds,
    };
  };

  const handleOverlapDismiss = () => {
    setOverlapModalOpen(false);
    occurrenceSectionRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  const performSubmit = async () => {
    if (!form) return;
    setSaving(true);
    const res = await nightsApi.updateTable(tableId, patchPayload());
    setSaving(false);
    setHoldDialogOpen(false);
    if (res.error) {
      applyApiError(res.error);
      return;
    }
    if (status === 'DRAFT' && roomTableId) {
      setSavedRoomTableId(roomTableId);
    }
    router.push(scoped(`/nights/tables/${tableId}`));
  };

  const submit = () => {
    if (!form) return;
    setFormError('');
    const clientErrors = validateNightTableSession(form, {
      mode: 'editSave',
      occurrenceId,
      roomTableId,
      roomTableMaxPlayers,
      t: tn,
    });
    if (hasFieldErrors(clientErrors)) {
      setFieldErrors(clientErrors);
      return;
    }
    setFieldErrors({});
    const shouldConfirmHold =
      status === 'DRAFT' &&
      roomTableId &&
      roomTableId !== savedRoomTableId &&
      selectedOcc?.starts_at;
    if (shouldConfirmHold) {
      setHoldEndsAt(
        draftHoldEndsAt(new Date(selectedOcc.starts_at), new Date())
      );
      setHoldDialogOpen(true);
      return;
    }
    void performSubmit();
  };

  const publish = async () => {
    if (!form) return;
    setFormError('');
    const clientErrors = validateNightTableSession(form, {
      mode: 'editPublish',
      occurrenceId,
      roomTableId,
      roomTableMaxPlayers,
      t: tn,
    });
    if (hasFieldErrors(clientErrors)) {
      setFieldErrors(clientErrors);
      return;
    }
    setFieldErrors({});
    const updateRes = await nightsApi.updateTable(tableId, patchPayload());
    if (updateRes.error) {
      applyApiError(updateRes.error);
      return;
    }
    const pubRes = await nightsApi.publishTable(tableId);
    if (pubRes.error) {
      if (isGmScheduleOverlapError(pubRes.error)) {
        setOverlapModalOpen(true);
        return;
      }
      applyApiError(pubRes.error);
      return;
    }
    router.push(scoped('/nights'));
  };

  const occurrenceOptions = occurrences.map((o) => ({
    value: o.id,
    label: `${formatDate(o.starts_at, locale, o.organization_timezone)} · ${formatTime(o.starts_at, locale, o.organization_timezone)}`,
  }));

  if (loading) {
    return <p className="text-slate-600 dark:text-slate-300">{tc('loading')}</p>;
  }
  if (!form) {
    return <p className="text-red-500 text-sm">{loadError || 'Not found'}</p>;
  }

  return (
    <div className="max-w-xl mx-auto space-y-4">
      <GmDoubleBookingModal isOpen={overlapModalOpen} onClose={handleOverlapDismiss} />
      {holdEndsAt ? (
        <DraftTableHoldDialog
          isOpen={holdDialogOpen}
          holdEndsAt={holdEndsAt}
          organizationTimezone={selectedOcc?.organization_timezone}
          confirmLabel={tc('save')}
          onClose={() => setHoldDialogOpen(false)}
          onConfirm={() => void performSubmit()}
          isLoading={saving}
        />
      ) : null}
      <Link
        href={scoped(`/nights/tables/${tableId}`)}
        className="text-sm text-slate-600 dark:text-slate-400 hover:underline"
      >
        ← {t('title')}
      </Link>
      <Card className="p-6 space-y-4">
        <h1 className="text-xl font-bold text-slate-900 dark:text-white">{t('editTable')}</h1>

        {status === 'DRAFT' && (
          <div ref={occurrenceSectionRef} className="space-y-4">
            <Select
              label={tn('selectOccurrence')}
              name="occurrenceId"
              value={occurrenceId}
              error={fieldErrors.occurrence}
              onChange={(e) => {
                clearFieldError('occurrence');
                setOccurrenceId(e.target.value);
                setRoomTableId('');
                setRoomTableMaxPlayers(null);
              }}
              options={occurrenceOptions}
            />
            {selectedOcc && (
              <VenuePicker
                key={occurrenceId}
                organizationId={selectedOcc.organization_id}
                occurrenceId={occurrenceId}
                allowedRoomTableIds={selectedOcc.series_room_table_ids ?? null}
                currentRoomTableId={roomTableId || null}
                tableError={fieldErrors.roomTable}
                onClearTableError={() => clearFieldError('roomTable')}
                onSelect={(id, _path, maxPlayers) => {
                  clearFieldError('roomTable');
                  setRoomTableId(id);
                  setRoomTableMaxPlayers(maxPlayers);
                  setForm((prev) =>
                    prev ? clampPlayersToVenueCap(prev, maxPlayers) : prev
                  );
                }}
              />
            )}
          </div>
        )}

        <NightTableFormFields
          values={form}
          onChange={setForm}
          roomTableMaxPlayers={roomTableMaxPlayers}
          fieldErrors={fieldErrors}
          onClearFieldError={clearFieldError}
          seriesAgeBounds={{
            seriesMinAge: selectedOcc?.series_min_age,
            seriesMaxAge: selectedOcc?.series_max_age,
          }}
        />
        {organizationId && tableSnapshot && user?.id === tableSnapshot.created_by_user_id && (
          <NightTableCoGmSection
            table={tableSnapshot}
            organizationId={organizationId}
            isPrimaryHost
            onRefresh={load}
          />
        )}
        <NightTableCoverFields
          tableId={tableId}
          gameSystemImageUrl={gameSystemImageUrl}
          tableImageUrl={tableImageUrl}
          tableImageExternalUrl={tableImageExternalUrl}
          onCoverChange={() => void load()}
        />
        {status === 'DRAFT' && organizationId && user && (
          <DraftRosterPicker
            organizationId={organizationId}
            hostUserId={user.id}
            minAge={
              form.useAgeLimit && form.minAge !== '' ? Number(form.minAge) : null
            }
            value={rosterUserIds}
            onChange={setRosterUserIds}
            error={fieldErrors.draftRoster}
            onClearError={() => clearFieldError('draftRoster')}
          />
        )}
        {formError ? <p className="text-red-500 text-sm">{formError}</p> : null}
        <div className="flex flex-wrap gap-2">
          <Button onClick={submit}>{tc('save')}</Button>
          {status === 'DRAFT' && (
            <Button variant="secondary" onClick={publish}>
              {tn('publishTable')}
            </Button>
          )}
          <Button
            variant="secondary"
            onClick={() => router.push(scoped(`/nights/tables/${tableId}`))}
          >
            {tc('cancel')}
          </Button>
        </div>
      </Card>
    </div>
  );
}