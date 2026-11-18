'use client';

import { useCallback, useEffect, useState } from 'react';
import { useParams } from 'next/navigation';
import { useTranslations } from 'next-intl';
import { Link, useRouter } from '@/i18n/routing';
import { Button, Card } from '@/components/ui';
import { nightsApi } from '@/lib/api';
import { useAuth } from '@/contexts/AuthContext';
import { useOptionalOrg } from '@/contexts/OrgContext';
import { scopedPath } from '@/lib/orgPaths';
import {
  NightTableFormFields,
  NightTableFormValues,
} from '@/components/nights/NightTableFormFields';

export default function EditNightTablePage() {
  const params = useParams();
  const tableId = params.id as string;
  const t = useTranslations('NightTable');
  const tn = useTranslations('Nights');
  const tc = useTranslations('Common');
  const router = useRouter();
  const { isAuthenticated, user, isLoading: authLoading } = useAuth();
  const orgSlug = useOptionalOrg()?.slug;
  const scoped = (path: string) => scopedPath(orgSlug, path);
  const [form, setForm] = useState<NightTableFormValues | null>(null);
  const [status, setStatus] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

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
    setLoading(false);
  }, [tableId, user, router]);

  useEffect(() => {
    if (authLoading) return;
    if (!isAuthenticated) {
      router.push(orgSlug ? `/${orgSlug}/auth/login` : '/auth/login');
      return;
    }
    load();
  }, [authLoading, isAuthenticated, load, router]);

  const patchPayload = () => ({
    title: form!.title,
    game_system_name: form!.gameSystemName || undefined,
    description: form!.description || undefined,
    language: form!.language,
    max_players: form!.maxPlayers,
    min_players:
      form!.useMinPlayers && form!.minPlayers !== '' ? form!.minPlayers : null,
    min_age: form!.useAgeLimit && form!.minAge !== '' ? form!.minAge : null,
  });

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
      setError(pubRes.error.message);
      return;
    }
    router.push(scoped('/nights'));
  };

  if (loading || !form) {
    return <p className="text-slate-600 dark:text-slate-300">{tc('loading')}</p>;
  }

  return (
    <div className="max-w-xl mx-auto space-y-4">
      <Link
        href={scoped(`/nights/tables/${tableId}`)}
        className="text-sm text-slate-600 dark:text-slate-400 hover:underline"
      >
        ← {t('title')}
      </Link>
      <Card className="p-6 space-y-4">
        <h1 className="text-xl font-bold text-slate-900 dark:text-white">{t('editTable')}</h1>
        <NightTableFormFields values={form} onChange={setForm} />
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
