'use client';

import { useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { Link } from '@/i18n/routing';
import { Button } from '@/components/ui';
import { OrgHeaderIcon } from '@/components/layout/OrgHeaderIcon';
import { HomePreviewTableCard } from '@/components/home/HomePreviewTableCard';
import {
  organizationsApi,
  type HomePreviewOrgRow,
} from '@/lib/api/endpoints/organizations';
import { useAuth } from '@/contexts/AuthContext';
import { useActiveOrg } from '@/contexts/ActiveOrgContext';
import { apiErrorMessage } from '@/lib/api/client';

export function PublicOrgRows() {
  const t = useTranslations('Home');
  const tCommon = useTranslations('Common');
  const { isAuthenticated } = useAuth();
  const { activeOrganizationId, isAllOrganizations } = useActiveOrg();
  const [rows, setRows] = useState<HomePreviewOrgRow[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const showSignup = !isAuthenticated;
  const previewOnly = !isAuthenticated;
  const singleMemberOrg =
    isAuthenticated && Boolean(activeOrganizationId) && !isAllOrganizations;

  useEffect(() => {
    let cancelled = false;
    setError(null);
    const load = async () => {
      const orgId = singleMemberOrg ? activeOrganizationId : undefined;
      const res = await organizationsApi.homePreview(orgId ?? undefined);
      if (cancelled) return;
      if (res.error) {
        setError(apiErrorMessage(res.error));
        setRows([]);
        return;
      }
      setRows(res.data ?? []);
    };
    void load();
    return () => {
      cancelled = true;
    };
  }, [activeOrganizationId, isAllOrganizations, singleMemberOrg]);

  if (rows === null) {
    return (
      <section className="py-8 text-center text-sm text-slate-500 dark:text-slate-400">
        {tCommon('loading')}
      </section>
    );
  }

  if (error) {
    return (
      <section className="py-8 text-center text-sm text-red-600 dark:text-red-400">{error}</section>
    );
  }

  if (rows.length === 0) {
    return (
      <section className="py-12 text-center space-y-2 border-t border-slate-200 dark:border-slate-800">
        <h2 className="text-2xl font-bold text-slate-900 dark:text-white">{t('upcomingEvents')}</h2>
        <p className="text-slate-600 dark:text-slate-400">{t('noEvents')}</p>
        <p className="text-sm text-slate-500 dark:text-slate-500">{t('noEventsDescription')}</p>
      </section>
    );
  }

  return (
    <section className="space-y-10 pt-8 border-t border-slate-200 dark:border-slate-800">
      <div className="text-center md:text-left">
        <h2 className="text-2xl font-bold text-slate-900 dark:text-white">{t('upcomingEvents')}</h2>
        <p className="text-slate-600 dark:text-slate-400 mt-1">{t('publicOrgsIntro')}</p>
      </div>
      <div className="space-y-8">
        {rows.map((row) => (
          <article
            key={row.id}
            className="rounded-2xl border border-slate-200 dark:border-slate-700 bg-slate-50/80 dark:bg-slate-900/40 p-6 md:p-8 shadow-sm space-y-6"
          >
            <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex items-center gap-3 min-w-0">
                {row.icon_url ? (
                  <OrgHeaderIcon src={row.icon_url} alt="" />
                ) : (
                  <span
                    className="flex h-10 w-10 items-center justify-center rounded-lg bg-slate-200 dark:bg-slate-700 text-lg"
                    aria-hidden
                  >
                    🎲
                  </span>
                )}
                <Link
                  href={
                    isAuthenticated ? `/${row.slug}/nights` : `/${row.slug}/auth/register`
                  }
                  className="text-xl font-semibold text-slate-900 dark:text-white hover:underline truncate"
                >
                  {row.name}
                </Link>
              </div>
              <div className="flex flex-wrap items-center gap-3 sm:justify-end">
                {isAuthenticated && !previewOnly ? (
                  <Link href={`/${row.slug}/nights`}>
                    <Button variant="ghost" size="sm">
                      {tCommon('clubNights')}
                    </Button>
                  </Link>
                ) : null}
                {showSignup ? (
                  <Link href={`/${row.slug}/auth/register`}>
                    <Button variant="primary" size="sm">
                      {t('signUpForOrg', { org: row.name })}
                    </Button>
                  </Link>
                ) : null}
              </div>
            </div>
            {row.tables.length > 0 ? (
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {row.tables.map((table) => (
                  <HomePreviewTableCard
                    key={table.id}
                    table={table}
                    orgSlug={row.slug}
                    orgTimezone={row.timezone}
                    previewOnly={previewOnly}
                  />
                ))}
              </div>
            ) : (
              <p className="text-sm text-slate-600 dark:text-slate-400">{t('orgNoTablesYet')}</p>
            )}
          </article>
        ))}
      </div>
    </section>
  );
}