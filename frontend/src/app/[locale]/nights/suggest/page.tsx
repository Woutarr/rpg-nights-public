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
import { isGmScheduleOverlapError } from '@/lib/nights/gmScheduleOverlap';

const emptyForm: NightTableFormValues = {
  title: '',
  gameSystemName: '',
  language: 'nl',
  maxPlayers: 5,
  useMinPlayers: false,
  minPlayers: '',
  useAgeLimit: false,
  minAge: '',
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
  const [hostOrgs, setHostOrgs] = useState<{ id: string; name: string }[]>([]);
  const [organizationId, setOrganizationId] = useState(initialOrgId);
  const [occurrences, setOccurrences] = useState<NightOccurrence[]>([]);
  const [occurrenceId, setOccurrenceId] = useState('');
  const [roomTableId, setRoomTableId] = useState('');
  const [pathLabel, setPathLabel] = useState('');
  const [form, setForm] = useState<NightTableFormValues>(emptyForm);
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [overlapModalOpen, setOverlapModalOpen] = useState(false);
  const occurrenceSectionRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (authLoading) return;
    if (!isAuthenticated) {
      router.push(orgSlug ? `/${orgSlug}/auth/login` : '/auth/login');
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

  const selectedOcc = occurrences.find((o) => o.id === occurrenceId);

  useEffect(() => {
    setRoomTableId('');
    setPathLabel('');
  }, [occurrenceId]);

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
  });

  const saveDraft = async () => {
    setError('');
    if (!form.title.trim()) {
      setError(t('titleRequired'));
      return;
    }
    setSubmitting(true);
    const res = await nightsApi.createTable(buildPayload(false));
    setSubmitting(false);
    if (res.error) {
      setError(res.error.message || 'Error');
      return;
    }
    router.push(scoped(`/nights/tables/${res.data!.id}/edit`));
  };

  const publish = async () => {
    setError('');
    if (!form.title.trim()) {
      setError(t('titleRequired'));
      return;
    }
    if (!occurrenceId || !roomTableId || !form.gameSystemName.trim()) {
      setError(t('publishRequired'));
      return;
    }
    if (!form.maxPlayers || form.maxPlayers < 1) {
      setError(t('maxPlayersRequired'));
      return;
    }
    if (
      form.useMinPlayers &&
      form.minPlayers !== '' &&
      form.minPlayers > form.maxPlayers
    ) {
      setError(t('minPlayersExceedsMax'));
      return;
    }
    setSubmitting(true);
    const res = await nightsApi.createTable(buildPayload(true));
    setSubmitting(false);
    if (res.error) {
      if (isGmScheduleOverlapError(res.error)) {
        setOverlapModalOpen(true);
        return;
      }
      setError(res.error.message || 'Error');
      return;
    }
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

  return (
    <div className="max-w-xl mx-auto">
      <GmDoubleBookingModal isOpen={overlapModalOpen} onClose={handleOverlapDismiss} />
      <Card className="p-6 space-y-4">
        <h1 className="text-xl font-bold text-slate-900 dark:text-white">{t('suggestTable')}</h1>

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
            value={occurrenceId}
            onChange={(e) => setOccurrenceId(e.target.value)}
            options={occurrenceOptions}
          />
        </div>

        {selectedOcc && (
          <VenuePicker
            organizationId={selectedOcc.organization_id}
            occurrenceId={occurrenceId}
            onSelect={(id, path) => {
              setRoomTableId(id);
              setPathLabel(path);
            }}
          />
        )}

        <NightTableFormFields values={form} onChange={setForm} />

        {pathLabel && (
          <p className="text-sm text-slate-600 dark:text-slate-300">
            {t('venuePath')}: {pathLabel}
          </p>
        )}

        {error && <p className="text-red-500 text-sm">{error}</p>}

        <div className="flex flex-wrap gap-2">
          <Button onClick={saveDraft} disabled={submitting} variant="secondary">
            {t('saveDraft')}
          </Button>
          <Button onClick={publish} disabled={submitting}>
            {t('publishTable')}
          </Button>
          <Button variant="secondary" onClick={() => router.push(scoped('/nights'))}>
            {tc('cancel')}
          </Button>
        </div>
      </Card>
    </div>
  );
}
