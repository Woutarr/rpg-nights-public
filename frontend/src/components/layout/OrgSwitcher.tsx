'use client';

import { useId } from 'react';
import { useTranslations } from 'next-intl';
import { useAuth } from '@/contexts/AuthContext';
import { ALL_ORGS_SLUG, useActiveOrg } from '@/contexts/ActiveOrgContext';
import { cn } from '@/lib/utils';

export function OrgSwitcher({
  className,
  showSeparator = true,
}: {
  className?: string;
  /** When false, omit the decorative dot before the select (e.g. admin toolbar). */
  showSeparator?: boolean;
}) {
  const t = useTranslations('Common');
  const { user } = useAuth();
  const selectId = useId();
  const {
    showOrgSwitcher,
    selectableOrgs,
    switcherValue,
    setActiveOrgBySlug,
  } = useActiveOrg();

  if (!showOrgSwitcher) {
    return null;
  }

  const isSuperAdmin = user?.global_role === 'SUPER_ADMIN';

  return (
    <div className={cn('flex items-center min-w-0', className)}>
      {showSeparator ? (
        <span
          className="hidden sm:inline text-lg font-bold text-ludis-primary mr-1"
          aria-hidden
        >
          ·
        </span>
      ) : null}
      <label className="sr-only" htmlFor={selectId}>
        {t('selectOrganization')}
      </label>
      <select
        id={selectId}
        value={switcherValue}
        onChange={(e) => setActiveOrgBySlug(e.target.value)}
        className={cn(
          'text-sm font-medium rounded-lg border px-2 py-1 max-w-[12rem] sm:max-w-[14rem] truncate',
          'bg-transparent transition-colors'
        )}
        style={{
          color: 'var(--color-text-secondary)',
          borderColor: 'var(--color-border)',
        }}
      >
        {isSuperAdmin && (
          <option value={ALL_ORGS_SLUG}>{t('allOrganizations')}</option>
        )}
        {selectableOrgs.map((org) => (
          <option key={org.id} value={org.slug}>
            {org.name}
          </option>
        ))}
      </select>
    </div>
  );
}