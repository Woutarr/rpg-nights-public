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
import { scopedPath } from '@/lib/orgPaths';
import { isSuperAdmin } from '@/lib/auth/roles';

export interface NightsBrowseViewProps {
  fixedOrganizationId?: string;
  orgSlug?: string;
}

export function NightsBrowseView({
  fixedOrganizationId,
  orgSlug,
}: NightsBrowseViewProps) {
  const t = useTranslations('Nights');
  const tc = useTranslations('Common');
  const locale = useLocale();
  const { isAuthenticated, user } = useAuth();
  const [organizers, setOrganizers] = useState<OrganizationSummary[]>([]);
  const [canHost, setCanHost] = useState(false);
  const [organizationId, setOrganizationId] = useState(fixedOrganizationId ?? '');
  const [occurrences, setOccurrences] = useState<NightOccurrence[]>([]);
  const [selectedId, setSelectedId] = useState('');
  const [tables, setTables] = useState<NightTable[]>([]);
  const [tablesLoading, setTablesLoading] = useState(false);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const scoped = (path: string) => scopedPath(orgSlug, path);

  useEffect(() => {
    nightsApi.listNightOrganizers().then((res) => {
      if (res.error) {
        setLoadError(res.error.message);
      } else if (res.data?.length) {
        const list = fixedOrganizationId
          ? res.data.filter((o) => o.id === fixedOrganizationId)
          : res.data;
        setOrganizers(list);
        if (fixedOrganizationId) {
          setOrganizationId(fixedOrganizationId);
        } else if (list.length) {
          setOrganizationId(list[0].id);
        }
      }
      setLoading(false);
    });
  }, [isAuthenticated, fixedOrganizationId]);

  useEffect(() => {
    if (!isAuthenticated || isSuperAdmin(user)) {
      setCanHost(false);
      return;
    }
    nightsApi.listHostOrganizers().then((res) => {
      const hosts = res.data ?? [];
      if (fixedOrganizationId) {
        setCanHost(hosts.some((h) => h.id === fixedOrganizationId));
      } else {
        setCanHost(hosts.length > 0);
      }
    });
  }, [isAuthenticated, user, fixedOrganizationId]);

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
      setTablesLoading(false);
      return;
    }
    let cancelled = false;
    setTablesLoading(true);
    nightsApi.listOccurrenceTables(selectedId).then((res) => {
      if (cancelled) return;
      setTables(res.data ?? []);
      setTablesLoading(false);
    });
    return () => {
      cancelled = true;
    };
  }, [selectedId, isAuthenticated]);

  const organizerOptions = useMemo(
    () => organizers.map((o) => ({ value: o.id, label: o.name })),
    [organizers]
  );

  const occurrenceOptions = occurrences.map((o) => ({
    value: o.id,
    label: `${formatDate(o.starts_at, locale, o.organization_timezone)} · ${formatTime(o.starts_at, locale, o.organization_timezone)}`,
  }));

  const suggestBase = scoped('/nights/suggest');
  const suggestHref =
    organizationId && selectedId
      ? `${suggestBase}?organizationId=${organizationId}&occurrenceId=${selectedId}`
      : suggestBase;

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
          {!fixedOrganizationId && (
            <Select
              label={t('selectOrganizer')}
              value={organizationId}
              onChange={(e) => setOrganizationId(e.target.value)}
              options={organizerOptions}
            />
          )}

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

              <div className="grid items-stretch gap-3 sm:grid-cols-2">
                {tables.map((table) => (
                  <NightTableCard
                    key={table.id}
                    table={table}
                    locale={locale}
                    currentUserId={user?.id}
                    isAuthenticated={isAuthenticated}
                    orgSlug={orgSlug}
                  />
                ))}
              </div>
              {!tablesLoading && tables.length === 0 && (
                <div
                  data-testid="night-no-tables"
                  className="rounded-lg border border-dashed border-slate-300 dark:border-slate-700 p-6 text-center space-y-3"
                >
                  <p className="font-medium text-slate-900 dark:text-white">{t('noTablesTitle')}</p>
                  <p className="text-sm text-slate-600 dark:text-slate-300">
                    {isAuthenticated && canHost ? t('noTablesHostHint') : t('noTablesPlayerHint')}
                  </p>
                  {isAuthenticated && canHost && (
                    <Link href={suggestHref} className="inline-block">
                      <Button>{t('suggestTable')}</Button>
                    </Link>
                  )}
                </div>
              )}
            </>
          )}
        </>
      )}
    </div>
  );
}