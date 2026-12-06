'use client';

import { useEffect, useRef, useState } from 'react';
import { useTranslations, useLocale } from 'next-intl';
import { useSearchParams } from 'next/navigation';
import { useRouter } from '@/i18n/routing';
import { Button, Card, Select } from '@/components/ui';
import { nightsApi, NightOccurrence } from '@/lib/api';
import { VenuePicker } from '@/components/nights/VenuePicker';
import {
  NightTableFormFields,
  NightTableFormValues,
} from '@/components/nights/NightTableFormFields';
import { formatDate, formatTime } from '@/lib/utils';
import { useAuth } from '@/contexts/AuthContext';
import { useOptionalOrg } from '@/contexts/OrgContext';
import { scopedPath } from '@/lib/orgPaths';
import { GmDoubleBookingModal } from '@/components/nights/GmDoubleBookingModal';
import { DraftTableHoldDialog } from '@/components/nights/DraftTableHoldDialog';
import { draftHoldEndsAt } from '@/lib/nights/draftSeatHold';
import { DraftRosterPicker } from '@/components/nights/DraftRosterPicker';
import { NightTableCoverFields } from '@/components/nights/NightTableCoverFields';
import { isGmScheduleOverlapError } from '@/lib/nights/gmScheduleOverlap';
import { useRedirectSuperAdminFromClubPlayer } from '@/hooks/useRedirectSuperAdminFromClubPlayer';
import { isSuperAdmin } from '@/lib/auth/roles';
import { mergeSeriesAgeBoundsIntoForm } from '@/lib/nights/seriesAgeForm';
import { clampPlayersToVenueCap } from '@/lib/nights/venuePlayerCap';
import {
  hasFieldErrors,
  mapNightTableApiError,
  type NightTableSessionFieldErrors,
  validateNightTableSession,
} from '@/lib/nights/nightTableFieldErrors';
import { useScrollToFieldErrors } from '@/lib/forms/useScrollToFieldErrors';

const emptyForm: NightTableFormValues = {
  title: '',
  gameSystemName: '',
  language: 'nl',
  maxPlayers: 5,
  useMinPlayers: false,
  minPlayers: '',
  useAgeLimit: false,
  minAge: '',
  useMaxAge: false,
  maxAge: '',
  description: '',
};

export default function SuggestNightTablePage() {
  const t = useTranslations('Nights');
  const tc = useTranslations('Common');
  const locale = useLocale();
  const router = useRouter();
  const { user, isAuthenticated, isLoading: authLoading } = useAuth();
  const org = useOptionalOrg();
  const orgSlug = org?.slug;
  const fixedOrganizationId = org?.id;
  const scoped = (path: string) => scopedPath(orgSlug, path);
  const searchParams = useSearchParams();
  const initialOrgId =
    fixedOrganizationId ?? searchParams.get('organizationId') ?? '';
  const initialOccId = searchParams.get('occurrenceId') ?? '';
  const fromHistoryId = searchParams.get('fromHistory') ?? '';
  const [hostOrgs, setHostOrgs] = useState<{ id: string; name: string }[]>([]);
  const [organizationId, setOrganizationId] = useState(initialOrgId);
  const [occurrences, setOccurrences] = useState<NightOccurrence[]>([]);
  const [occurrenceId, setOccurrenceId] = useState('');
  const [roomTableId, setRoomTableId] = useState('');
  const [roomTableMaxPlayers, setRoomTableMaxPlayers] = useState<number | null>(null);
  const [form, setForm] = useState<NightTableFormValues>(emptyForm);
  const [formError, setFormError] = useState('');
  const [fieldErrors, setFieldErrors] = useState<NightTableSessionFieldErrors>({});
  const [submitting, setSubmitting] = useState(false);
  const [overlapModalOpen, setOverlapModalOpen] = useState(false);
  const [holdDialogOpen, setHoldDialogOpen] = useState(false);
  const [holdEndsAt, setHoldEndsAt] = useState<Date | null>(null);
  const [rosterUserIds, setRosterUserIds] = useState<string[]>([]);
  const [previousPlayerIds, setPreviousPlayerIds] = useState<string[]>([]);
  const [historyPrefillLoading, setHistoryPrefillLoading] = useState(false);
  const [gameSystemImageUrl, setGameSystemImageUrl] = useState<string | null>(null);
  const [coverPendingFile, setCoverPendingFile] = useState<File | null>(null);
  const [coverLinkDraft, setCoverLinkDraft] = useState('');
  const [coverSuggestAsDefault, setCoverSuggestAsDefault] = useState(false);
  const occurrenceSectionRef = useRef<HTMLDivElement>(null);
  const { blocked: superAdminBlocked } = useRedirectSuperAdminFromClubPlayer();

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

  useEffect(() => {
    if (authLoading) return;
    if (!isAuthenticated) {
      router.push(orgSlug ? `/${orgSlug}/auth/login` : '/auth/login');
      return;
    }
    if (isSuperAdmin(user)) {
      router.replace('/admin');
      return;
    }
    nightsApi.listHostOrganizers().then((res) => {
      const data = res.data ?? [];
      const allowed = fixedOrganizationId
        ? data.filter((o) => o.id === fixedOrganizationId)
        : data;
      if (allowed.length) {
        setHostOrgs(allowed);
        const pick =
          initialOrgId && allowed.some((o) => o.id === initialOrgId)
            ? initialOrgId
            : allowed[0].id;
        setOrganizationId(pick);
      } else {
        router.replace(scoped('/nights'));
      }
    });
  }, [authLoading, isAuthenticated, user, router, initialOrgId, orgSlug, fixedOrganizationId]);

  useEffect(() => {
  if (!organizationId) return;
    nightsApi.listOpenOccurrences(organizationId).then((res) => {
      if (res.data?.length) {
        setOccurrences(res.data);
        const pick =
          initialOccId && res.data.some((o) => o.id === initialOccId)
            ? initialOccId
            : res.data[0].id;
        setOccurrenceId(pick);
      } else {
        setOccurrences([]);
        setOccurrenceId('');
      }
    });
  }, [organizationId, initialOccId]);

  useEffect(() => {
    if (!fromHistoryId || !isAuthenticated) return;
    setHistoryPrefillLoading(true);
    nightsApi.getHistoryDetail(fromHistoryId).then((res) => {
      if (!res.data) {
        setHistoryPrefillLoading(false);
        return;
      }
      const d = res.data;
      setOrganizationId(d.organization_id);
      setPreviousPlayerIds(d.confirmed_players.map((p) => p.user_id));
      setForm({
        title: d.title,
        gameSystemName: d.game_system_name ?? '',
        language: (d.language as 'nl' | 'en') ?? 'nl',
        maxPlayers: d.max_players ?? 5,
        useMinPlayers: d.min_players != null && d.min_players > 0,
        minPlayers: d.min_players ?? '',
        useAgeLimit:
          (d.min_age != null && d.min_age > 0) || d.max_age != null,
        minAge: d.min_age ?? '',
        useMaxAge: d.max_age != null,
        maxAge: d.max_age ?? '',
        description: d.description ?? '',
      });
      setHistoryPrefillLoading(false);
    });
  }, [fromHistoryId, isAuthenticated]);

  const selectedOcc = occurrences.find((o) => o.id === occurrenceId);

  useEffect(() => {
    if (!selectedOcc || historyPrefillLoading) return;
    setForm((prev) =>
      mergeSeriesAgeBoundsIntoForm(prev, {
        seriesMinAge: selectedOcc.series_min_age,
        seriesMaxAge: selectedOcc.series_max_age,
      })
    );
  }, [
    occurrenceId,
    selectedOcc?.series_min_age,
    selectedOcc?.series_max_age,
    historyPrefillLoading,
  ]);

  useEffect(() => {
    if (form.gameSystemName.trim().length < 2) {
      setGameSystemImageUrl(null);
      return;
    }
    const handle = setTimeout(() => {
      nightsApi.searchGameSystems(form.gameSystemName).then((res) => {
        const match = res.data?.find(
          (s) => s.name.toLowerCase() === form.gameSystemName.trim().toLowerCase()
        );
        setGameSystemImageUrl(match?.image_url ?? null);
      });
    }, 200);
    return () => clearTimeout(handle);
  }, [form.gameSystemName]);

  useEffect(() => {
    setRoomTableId('');
    setRoomTableMaxPlayers(null);
  }, [occurrenceId]);

  const applyPendingCover = async (tableId: string) => {
    const suggestOpts =
      coverSuggestAsDefault && !gameSystemImageUrl
        ? { suggestAsDefault: true as const }
        : undefined;
    if (coverPendingFile) {
      await nightsApi.uploadNightTableImage(tableId, coverPendingFile, suggestOpts);
    } else if (coverLinkDraft.trim()) {
      await nightsApi.setNightTableImageUrl(
        tableId,
        coverLinkDraft.trim(),
        suggestOpts
      );
    }
  };

  const buildPayload = (publish: boolean) => ({
    title: form.title,
    publish,
    occurrence_id: occurrenceId || undefined,
    room_table_id: roomTableId || undefined,
    game_system_name: form.gameSystemName || undefined,
    description: form.description || undefined,
    language: form.language,
    max_players: form.maxPlayers,
    min_players:
      form.useMinPlayers && form.minPlayers !== '' ? form.minPlayers : undefined,
    min_age: form.useAgeLimit && form.minAge !== '' ? form.minAge : undefined,
    max_age: form.useMaxAge && form.maxAge !== '' ? form.maxAge : undefined,
    draft_roster_user_ids: rosterUserIds.length ? rosterUserIds : undefined,
  });

  const performSaveDraft = async () => {
    setSubmitting(true);
    const res = fromHistoryId
      ? await nightsApi.copyHistoryTable(fromHistoryId, {
          occurrence_id: occurrenceId,
          user_ids: rosterUserIds,
        })
      : await nightsApi.createTable(buildPayload(false));
    setSubmitting(false);
    setHoldDialogOpen(false);
    if (res.error) {
      applyApiError(res.error);
      return;
    }
    await applyPendingCover(res.data!.id);
    router.push(scoped(`/nights/tables/${res.data!.id}/edit`));
  };

  const saveDraft = () => {
    setFormError('');
    const clientErrors = validateNightTableSession(form, {
      mode: 'draft',
      occurrenceId,
      roomTableId,
      roomTableMaxPlayers,
      t,
    });
    if (hasFieldErrors(clientErrors)) {
      setFieldErrors(clientErrors);
      return;
    }
    setFieldErrors({});
    const shouldConfirmHold =
      !fromHistoryId && roomTableId && selectedOcc?.starts_at;
    if (shouldConfirmHold) {
      setHoldEndsAt(
        draftHoldEndsAt(new Date(selectedOcc.starts_at), new Date())
      );
      setHoldDialogOpen(true);
      return;
    }
    void performSaveDraft();
  };

  const publish = async () => {
    setFormError('');
    const clientErrors = validateNightTableSession(form, {
      mode: 'publish',
      occurrenceId,
      roomTableId,
      roomTableMaxPlayers,
      t,
    });
    if (hasFieldErrors(clientErrors)) {
      setFieldErrors(clientErrors);
      return;
    }
    setFieldErrors({});
    setSubmitting(true);
    const res = await nightsApi.createTable(buildPayload(true));
    setSubmitting(false);
    if (res.error) {
      if (isGmScheduleOverlapError(res.error)) {
        setOverlapModalOpen(true);
        return;
      }
      applyApiError(res.error);
      return;
    }
    await applyPendingCover(res.data!.id);
    router.push(scoped('/nights'));
  };

  const handleOverlapDismiss = () => {
    setOverlapModalOpen(false);
    occurrenceSectionRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  const occurrenceOptions = occurrences.map((o) => ({
    value: o.id,
    label: `${formatDate(o.starts_at, locale, o.organization_timezone)} · ${formatTime(o.starts_at, locale, o.organization_timezone)}`,
  }));

  if (superAdminBlocked) return null;

  return (
    <div className="max-w-xl mx-auto">
      <GmDoubleBookingModal isOpen={overlapModalOpen} onClose={handleOverlapDismiss} />
      {holdEndsAt ? (
        <DraftTableHoldDialog
          isOpen={holdDialogOpen}
          holdEndsAt={holdEndsAt}
          organizationTimezone={selectedOcc?.organization_timezone}
          confirmLabel={t('saveDraft')}
          onClose={() => setHoldDialogOpen(false)}
          onConfirm={() => void performSaveDraft()}
          isLoading={submitting}
        />
      ) : null}
      <Card className="p-6 space-y-4">
        <h1 className="text-xl font-bold text-slate-900 dark:text-white">
          {fromHistoryId ? t('copyFromHistoryTitle') : t('suggestTable')}
        </h1>
        {historyPrefillLoading && (
          <p className="text-sm text-slate-600 dark:text-slate-300">{tc('loading')}</p>
        )}

        {hostOrgs.length > 1 && !fixedOrganizationId && (
          <Select
            label={t('selectOrganizer')}
            value={organizationId}
            onChange={(e) => setOrganizationId(e.target.value)}
            options={hostOrgs.map((o) => ({ value: o.id, label: o.name }))}
          />
        )}

        <div ref={occurrenceSectionRef}>
          <Select
            label={t('selectOccurrence')}
            name="occurrenceId"
            value={occurrenceId}
            error={fieldErrors.occurrence}
            onChange={(e) => {
              clearFieldError('occurrence');
              setOccurrenceId(e.target.value);
            }}
            options={occurrenceOptions}
          />
        </div>

        {selectedOcc && (
          <VenuePicker
            key={occurrenceId}
            organizationId={selectedOcc.organization_id}
            occurrenceId={occurrenceId}
            allowedRoomTableIds={selectedOcc.series_room_table_ids ?? null}
            tableError={fieldErrors.roomTable}
            onClearTableError={() => clearFieldError('roomTable')}
            onSelect={(id, _path, maxPlayers) => {
              clearFieldError('roomTable');
              setRoomTableId(id);
              setRoomTableMaxPlayers(maxPlayers);
              setForm((prev) => clampPlayersToVenueCap(prev, maxPlayers));
            }}
          />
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

        <NightTableCoverFields
          gameSystemImageUrl={gameSystemImageUrl}
          pendingFile={coverPendingFile}
          onPendingFileChange={setCoverPendingFile}
          onLinkDraftChange={setCoverLinkDraft}
          suggestAsDefault={coverSuggestAsDefault}
          onSuggestAsDefaultChange={setCoverSuggestAsDefault}
        />

        {organizationId && user && (
          <DraftRosterPicker
            organizationId={organizationId}
            hostUserId={user.id}
            minAge={
              form.useAgeLimit && form.minAge !== '' ? Number(form.minAge) : null
            }
            value={rosterUserIds}
            onChange={setRosterUserIds}
            previousPlayerIds={previousPlayerIds}
            showIncludePrevious={Boolean(fromHistoryId)}
            error={fieldErrors.draftRoster}
            onClearError={() => clearFieldError('draftRoster')}
          />
        )}

        {formError ? <p className="text-red-500 text-sm">{formError}</p> : null}

        <div className="flex flex-wrap gap-2">
          <Button onClick={saveDraft} disabled={submitting} variant="secondary">
            {t('saveDraft')}
          </Button>
          {!fromHistoryId && (
            <Button onClick={publish} disabled={submitting}>
              {t('publishTable')}
            </Button>
          )}
          <Button variant="secondary" onClick={() => router.push(scoped('/nights'))}>
            {tc('cancel')}
          </Button>
        </div>
      </Card>
    </div>
  );
}
