'use client';

import { useTranslations } from 'next-intl';
import { useActiveOrg, ALL_ORGS_SLUG } from '@/contexts/ActiveOrgContext';
import { Card, Select } from '@/components/ui';
import { useMemo } from 'react';

export function OrgScopeEmptyState() {
  const t = useTranslations('SuperAdmin.orgScope');
  const { selectableOrgs, setActiveOrgBySlug, switcherValue } = useActiveOrg();

  const options = useMemo(
    () => selectableOrgs.map((o) => ({ value: o.slug, label: o.name })),
    [selectableOrgs]
  );

  return (
    <Card>
      <Card.Content className="space-y-4 p-6">
        <p className="text-sm" style={{ color: 'var(--color-text-secondary)' }}>
          {t('selectOrgDescription')}
        </p>
        <div className="max-w-sm">
          <Select
            options={[{ value: '', label: t('selectOrgPlaceholder') }, ...options]}
            value={switcherValue === ALL_ORGS_SLUG ? '' : switcherValue}
            onChange={(e) => {
              const slug = e.target.value;
              if (slug) setActiveOrgBySlug(slug);
            }}
            aria-label={t('selectOrgLabel')}
          />
        </div>
      </Card.Content>
    </Card>
  );
}