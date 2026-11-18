'use client';

import { useEffect, useMemo, useState } from 'react';
import { useTranslations, useLocale } from 'next-intl';
import { Link } from '@/i18n/routing';
import { Button, Select } from '@/components/ui';
import { nightsApi, NightOccurrence, OrganizationSummary } from '@/lib/api';
import { formatDate, formatTime } from '@/lib/utils';
import { useAuth } from '@/contexts/AuthContext';
import { NightTableCard } from '@/components/nights/NightTableCard';
import type { NightTable } from '@/lib/api/endpoints/nights';

export default function NightsPage() {
  const t = useTranslations('Nights');
  const tc = useTranslations('Common');
  const locale = useLocale();
  const { isAuthenticated, user } = useAuth();
  const [organizers, setOrganizers] = useState<OrganizationSummary[]>([]);
  const [canHost, setCanHost] = useState(false);
  const [organizationId, setOrganizationId] = useState('');
  const [occurrences, setOccurrences] = useState<NightOccurrence[]>([]);
  const [selectedId, setSelectedId] = useState('');
  const [tables, setTables] = useState<NightTable[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  useEffect(() => {
    nightsApi.listNightOrganizers().then((res) => {
      if (res.error) {
        setLoadError(res.error.message);
      } else if (res.data?.length) {
        setOrganizers(res.data);
        setOrganizationId(res.data[0].id);
      }
      setLoading(false);
    });
  }, [isAuthenticated]);

  useEffect(() => {
    if (!isAuthenticated) {
      setCanHost(false);
      return;
    }
    nightsApi.listHostOrganizers().then((res) => {
      setCanHost((res.data?.length ?? 0) > 0);
    });
  }, [isAuthenticated]);

  useEffect(() => {
    if (!organizationId) {
      setOccurrences([]);
      setSelectedId('');
      return;
    }
    nightsApi.listOpenOccurrences(organizationId).then((res) => {
      if (res.data?.length) {
        setOccurrences(res.data);
        setSelectedId(res.data[0].id);
      } else {
        setOccurrences([]);
        setSelectedId('');
      }
    });
  }, [organizationId]);

  useEffect(() => {
    if (!selectedId) {
      setTables([]);
      return;
    }
    nightsApi.listOccurrenceTables(selectedId).then((res) => {
      if (res.data) setTables(res.data);
    });
  }, [selectedId, isAuthenticated]);

  const organizerOptions = useMemo(
    () => organizers.map((o) => ({ value: o.id, label: o.name })),
    [organizers]
  );

  const occurrenceOptions = occurrences.map((o) => ({
    value: o.id,
    label: `${formatDate(o.starts_at, locale)} · ${formatTime(o.starts_at, locale)}`,
  }));

  const suggestHref =
    organizationId && selectedId
      ? `/nights/suggest?organizationId=${organizationId}&occurrenceId=${selectedId}`
      : '/nights/suggest';

  if (loading) return <p className="text-slate-600 dark:text-slate-300">{tc('loading')}</p>;

  if (loadError) {
    return (
      <div className="max-w-4xl mx-auto space-y-2">
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">{t('title')}</h1>
        <p className="text-red-600 dark:text-red-400">{loadError}</p>
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">{t('title')}</h1>
        {isAuthenticated && canHost && (
          <Link href={suggestHref}>
            <Button>{t('suggestTable')}</Button>
          </Link>
        )}
      </div>

      {organizers.length === 0 ? (
        <p className="text-slate-600 dark:text-slate-300">{t('noOrganizers')}</p>
      ) : (
        <>
          <Select
            label={t('selectOrganizer')}
            value={organizationId}
            onChange={(e) => setOrganizationId(e.target.value)}
            options={organizerOptions}
          />

          {occurrences.length === 0 ? (
            <p className="text-slate-600 dark:text-slate-300">{t('noOccurrences')}</p>
          ) : (
            <>
              <Select
                label={t('selectOccurrence')}
                value={selectedId}
                onChange={(e) => setSelectedId(e.target.value)}
                options={occurrenceOptions}
              />

              <div className="grid gap-3 sm:grid-cols-2">
                {tables.map((table) => (
                  <NightTableCard
                    key={table.id}
                    table={table}
                    locale={locale}
                    currentUserId={user?.id}
                    isAuthenticated={isAuthenticated}
                  />
                ))}
              </div>
              {tables.length === 0 && (
                <p className="text-slate-600 dark:text-slate-300">{t('noOccurrences')}</p>
              )}
            </>
          )}
        </>
      )}
    </div>
  );
}
