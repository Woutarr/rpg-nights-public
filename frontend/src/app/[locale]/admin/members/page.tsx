'use client';

import { useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { Button, Card, Input, Select } from '@/components/ui';
import { useActiveOrg } from '@/contexts/ActiveOrgContext';
import { useAdminOrgScope } from '@/hooks/useAdminOrgScope';
import { AdminPageHeader } from '@/components/admin/AdminPageHeader';
import { InviteLinkButton } from '@/components/organizations/InviteLinkButton';
import { OrgScopeEmptyState } from '@/components/admin/OrgScopeEmptyState';
import {
  organizationsApi,
  OrganizationMember,
  OrganizationMemberRole,
} from '@/lib/api/endpoints/organizations';

export default function AdminMembersPage() {
  const t = useTranslations('SuperAdmin.members');
  const { activeOrg } = useActiveOrg();
  const { lockedOrgId, showOrgPicker } = useAdminOrgScope();
  const [organizationId, setOrganizationId] = useState('');
  const [members, setMembers] = useState<OrganizationMember[]>([]);
  const [email, setEmail] = useState('');
  const [role, setRole] = useState<OrganizationMemberRole>('GM');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (lockedOrgId) setOrganizationId(lockedOrgId);
  }, [lockedOrgId]);

  const refreshMembers = () => {
    if (!organizationId) return;
    organizationsApi.listMembers(organizationId).then((r) => {
      if (r.data) setMembers(r.data);
    });
  };

  useEffect(() => {
    refreshMembers();
  }, [organizationId]);

  const roleOptions: { value: OrganizationMemberRole; label: string }[] = [
    { value: 'GM', label: t('roleGm') },
    { value: 'MEMBER', label: t('roleMember') },
  ];

  const addMember = async () => {
    setError('');
    if (!organizationId || !email.trim()) {
      setError(t('emailRequired'));
      return;
    }
    setLoading(true);
    const res = await organizationsApi.addMember(organizationId, {
      email: email.trim(),
      role,
    });
    setLoading(false);
    if (res.error) {
      setError(res.error.message);
      return;
    }
    setEmail('');
    refreshMembers();
  };

  const updateRole = async (userId: string, newRole: OrganizationMemberRole) => {
    const res = await organizationsApi.updateMemberRole(organizationId, userId, newRole);
    if (!res.error) refreshMembers();
  };

  const toggleCollectPayments = async (userId: string, enabled: boolean) => {
    const res = await organizationsApi.updateMember(organizationId, userId, {
      can_collect_payments: enabled,
    });
    if (!res.error) refreshMembers();
  };

  const removeMember = async (userId: string) => {
    const res = await organizationsApi.removeMember(organizationId, userId);
    if (!res.error) refreshMembers();
  };

  return (
    <div className="space-y-6">
      <AdminPageHeader
        title={t('title')}
        actions={activeOrg?.slug ? <InviteLinkButton slug={activeOrg.slug} /> : null}
      />

      {showOrgPicker && !organizationId ? <OrgScopeEmptyState /> : null}

      {organizationId && (
        <>
          <Card className="p-4 space-y-3">
            <h3 className="font-medium text-slate-900 dark:text-white">{t('addMember')}</h3>
            <div className="flex flex-wrap gap-2 items-end">
              <Input
                label={t('email')}
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                type="email"
              />
              <Select
                label={t('role')}
                value={role}
                onChange={(e) => setRole(e.target.value as OrganizationMemberRole)}
                options={roleOptions}
              />
              <Button onClick={addMember} disabled={loading}>
                {t('add')}
              </Button>
            </div>
            {error && <p className="text-red-600 text-sm">{error}</p>}
          </Card>

          <Card className="p-4 space-y-2">
            <h3 className="font-medium text-slate-900 dark:text-white">{t('listTitle')}</h3>
            {members.length === 0 ? (
              <p className="text-slate-600 dark:text-slate-300">{t('empty')}</p>
            ) : (
              <ul className="divide-y divide-slate-200 dark:divide-slate-700">
                {members.map((m) => (
                  <li
                    key={m.membership_id}
                    className="py-2 flex flex-wrap items-center justify-between gap-2"
                  >
                    <div>
                      <p className="font-medium text-slate-900 dark:text-white">
                        {m.full_name || m.email}
                      </p>
                      <p className="text-sm text-slate-600 dark:text-slate-400">{m.email}</p>
                    </div>
                    <div className="flex flex-wrap gap-3 items-center">
                      <label className="flex items-center gap-2 text-sm text-slate-700 dark:text-slate-300">
                        <input
                          type="checkbox"
                          checked={
                            m.role === 'ADMIN' || Boolean(m.can_collect_payments)
                          }
                          disabled={m.role === 'ADMIN'}
                          onChange={(e) =>
                            void toggleCollectPayments(m.user_id, e.target.checked)
                          }
                          className="h-4 w-4 rounded border-slate-300"
                        />
                        {t('canCollectPayments')}
                      </label>
                      {m.role === 'ADMIN' ? (
                        <span className="text-sm text-slate-600">{t('roleAdmin')}</span>
                      ) : (
                        <>
                          <Select
                            value={m.role}
                            onChange={(e) =>
                              updateRole(m.user_id, e.target.value as OrganizationMemberRole)
                            }
                            options={roleOptions}
                            aria-label={t('role')}
                          />
                          <Button variant="ghost" size="sm" onClick={() => removeMember(m.user_id)}>
                            {t('remove')}
                          </Button>
                        </>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </>
      )}
    </div>
  );
}
