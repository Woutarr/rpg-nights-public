'use client';

import { useEffect, useMemo, useState } from 'react';
import { MultiSelect } from '@/components/ui/MultiSelect';
import { Select } from '@/components/ui';
import type { Organization } from '@/lib/api/endpoints/organizations';

export type OrgMembershipRole = 'ADMIN' | 'GM' | 'MEMBER';

export interface OrgMembershipEntry {
  organizationId: string;
  role: OrgMembershipRole;
  canCollectPayments?: boolean;
}

interface UserOrganizationMembershipEditorProps {
  organizations: Organization[];
  value: OrgMembershipEntry[];
  onChange: (entries: OrgMembershipEntry[]) => void;
  defaultRoleForNew?: OrgMembershipRole;
  roleLabels: Record<OrgMembershipRole, string>;
  selectOrganizationsLabel: string;
  membershipRoleLabel: string;
  canCollectPaymentsLabel?: string;
  disabled?: boolean;
}

const ROLE_OPTIONS: OrgMembershipRole[] = ['ADMIN', 'GM', 'MEMBER'];

export function UserOrganizationMembershipEditor({
  organizations,
  value,
  onChange,
  defaultRoleForNew = 'MEMBER',
  roleLabels,
  selectOrganizationsLabel,
  membershipRoleLabel,
  canCollectPaymentsLabel = 'Can collect payments',
  disabled = false,
}: UserOrganizationMembershipEditorProps) {
  const [search, setSearch] = useState('');

  const filteredOrgs = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return organizations;
    return organizations.filter((o) => o.name.toLowerCase().includes(q));
  }, [organizations, search]);

  const selectedIds = value.map((v) => v.organizationId);

  const handleMultiChange = (ids: string[]) => {
    const next: OrgMembershipEntry[] = [];
    for (const id of ids) {
      const existing = value.find((v) => v.organizationId === id);
      next.push(
        existing ?? { organizationId: id, role: defaultRoleForNew }
      );
    }
    onChange(next);
  };

  const setRole = (organizationId: string, role: OrgMembershipRole) => {
    onChange(
      value.map((e) =>
        e.organizationId === organizationId
          ? {
              ...e,
              role,
              canCollectPayments: role === 'ADMIN' ? false : e.canCollectPayments,
            }
          : e
      )
    );
  };

  const setCanCollectPayments = (organizationId: string, checked: boolean) => {
    onChange(
      value.map((e) =>
        e.organizationId === organizationId
          ? { ...e, canCollectPayments: checked }
          : e
      )
    );
  };

  const orgName = (id: string) => organizations.find((o) => o.id === id)?.name ?? id;

  useEffect(() => {
    setSearch('');
  }, [organizations.length]);

  return (
    <div className="space-y-4">
      <input
        type="search"
        value={search}
        onChange={(e) => setSearch(e.target.value)}
        placeholder="Search organisations…"
        className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-600 bg-white dark:bg-ludis-card text-sm"
        disabled={disabled}
      />
      <MultiSelect
        label={selectOrganizationsLabel}
        options={filteredOrgs.map((o) => ({ value: o.id, label: o.name }))}
        value={selectedIds}
        onChange={handleMultiChange}
        disabled={disabled}
      />
      {value.length > 0 && (
        <ul className="space-y-2" aria-label={membershipRoleLabel}>
          {value.map((entry) => (
            <li
              key={entry.organizationId}
              className="flex flex-wrap items-center gap-2 justify-between"
            >
              <span className="text-sm font-medium text-slate-900 dark:text-white">
                {orgName(entry.organizationId)}
              </span>
              <Select
                label={membershipRoleLabel}
                className="w-36"
                value={entry.role}
                onChange={(e) =>
                  setRole(entry.organizationId, e.target.value as OrgMembershipRole)
                }
                options={ROLE_OPTIONS.map((r) => ({
                  value: r,
                  label: roleLabels[r],
                }))}
                disabled={disabled}
              />
              <label className="flex items-center gap-2 text-xs text-slate-600 dark:text-slate-400">
                <input
                  type="checkbox"
                  checked={
                    entry.role === 'ADMIN' || Boolean(entry.canCollectPayments)
                  }
                  disabled={disabled || entry.role === 'ADMIN'}
                  onChange={(e) =>
                    setCanCollectPayments(entry.organizationId, e.target.checked)
                  }
                  className="h-4 w-4 rounded border-slate-300"
                />
                {canCollectPaymentsLabel}
              </label>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
