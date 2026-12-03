'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { useParams } from 'next/navigation';
import { useLocale, useTranslations } from 'next-intl';
import { Link, useRouter } from '@/i18n/routing';
import { Button, Card, Select } from '@/components/ui';
import { nightsApi, NightOccurrence } from '@/lib/api';
import { useAuth } from '@/contexts/AuthContext';
import { useOptionalOrg } from '@/contexts/OrgContext';
import { scopedPath } from '@/lib/orgPaths';
import {
  NightTableFormFields,
  NightTableFormValues,
} from '@/components/nights/NightTableFormFields';
import { VenuePicker } from '@/components/nights/VenuePicker';
import { GmDoubleBookingModal } from '@/components/nights/GmDoubleBookingModal';
import { DraftRosterPicker } from '@/components/nights/DraftRosterPicker';
import { isGmScheduleOverlapError } from '@/lib/nights/gmScheduleOverlap';
import { formatDate, formatTime } from '@/lib/utils';
import { NightTableCoverFields } from '@/components/nights/NightTableCoverFields';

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

  const [form, setForm] = useState<NightTableFormValues | null>(null);
  const [status, setStatus] = useState('');
  const [organizationId, setOrganizationId] = useState('');
  const [occurrences, setOccurrences] = useState<NightOccurrence[]>([]);
  const [occurrenceId, setOccurrenceId] = useState('');
  const [roomTableId, setRoomTableId] = useState('');
  const [pathLabel, setPathLabel] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [overlapModalOpen, setOverlapModalOpen] = useState(false);
  const [rosterUserIds, setRosterUserIds] = useState<string[]>([]);
  const [tableImageUrl, setTableImageUrl] = useState<string | null>(null);
  const [tableImageExternalUrl, setTableImageExternalUrl] = useState<string | null>(null);
  const [gameSystemImageUrl, setGameSystemImageUrl] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    const res = await nightsApi.getTable(tableId);
    if (res.error || !res.data) {
      setError(res.error?.message ?? 'Not found');
      setLoading(false);
      return;
    }
    const table = res.data;
    if (!user || table.created_by_user_id !== user.id) {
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
    if (table.room_table_id) {
      setRoomTableId(table.room_table_id);
    }
    if (table.venue_path) {
      setPathLabel(table.venue_path);
    }
    setForm({
      title: table.title,
      gameSystemName: table.game_system_name ?? '',
      language: (table.language as 'nl' | 'en') ?? 'nl',
      maxPlayers: table.max_players ?? 5,
      useMinPlayers: table.min_players != null && table.min_players > 0,
      minPlayers: table.min_players ?? '',
      useAgeLimit: table.min_age != null && table.min_age > 0,
      minAge: table.min_age ?? '',
      description: table.description ?? '',
    });
    setRosterUserIds(table.draft_roster_user_ids ?? []);
    setTableImageUrl(table.table_image_url ?? null);
    setTableImageExternalUrl(table.table_image_external_url ?? null);
    setGameSystemImageUrl(table.game_system_image_url ?? null);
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

  const submit = async () => {
    if (!form) return;
    setError('');
    if (!form.title) {
      setError(tn('titleRequired'));
      return;
    }
    const res = await nightsApi.updateTable(tableId, patchPayload());
    if (res.error) {
      setError(res.error.message);
      return;
    }
    router.push(scoped(`/nights/tables/${tableId}`));
  };

  const publish = async () => {
    if (!form) return;
    setError('');
    if (!form.maxPlayers || form.maxPlayers < 1) {
      setError(tn('maxPlayersRequired'));
      return;
    }
    const updateRes = await nightsApi.updateTable(tableId, patchPayload());
    if (updateRes.error) {
      setError(updateRes.error.message);
      return;
    }
    const pubRes = await nightsApi.publishTable(tableId);
    if (pubRes.error) {
      if (isGmScheduleOverlapError(pubRes.error)) {
        setOverlapModalOpen(true);
        return;
      }
      setError(pubRes.error.message);
      return;
    }
    router.push(scoped('/nights'));
  };

  const occurrenceOptions = occurrences.map((o) => ({
    value: o.id,
    label: `${formatDate(o.starts_at, locale, o.organization_timezone)} · ${formatTime(o.starts_at, locale, o.organization_timezone)}`,
  }));

  if (loading || !form) {
    return <p className="text-slate-600 dark:text-slate-300">{tc('loading')}</p>;
  }

  return (
    <div className="max-w-xl mx-auto space-y-4">
      <GmDoubleBookingModal isOpen={overlapModalOpen} onClose={handleOverlapDismiss} />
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
              value={occurrenceId}
              onChange={(e) => {
                setOccurrenceId(e.target.value);
                setRoomTableId('');
                setPathLabel('');
              }}
              options={occurrenceOptions}
            />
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
            {(pathLabel || roomTableId) && (
              <p className="text-sm text-slate-600 dark:text-slate-300">
                {tn('venuePath')}: {pathLabel || tn('table')}
              </p>
            )}
          </div>
        )}

        <NightTableFormFields values={form} onChange={setForm} />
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
          />
        )}
        {error && <p className="text-red-500 text-sm">{error}</p>}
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