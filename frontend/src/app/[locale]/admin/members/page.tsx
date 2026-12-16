'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import { useTranslations } from 'next-intl';
import { Button, Card, ConfirmDialog, Input, Modal, Select } from '@/components/ui';
import { DataGrid, type DataGridColumn } from '@/components/ui/DataGrid';
import { useActiveOrg } from '@/contexts/ActiveOrgContext';
import { useAdminOrgScope } from '@/hooks/useAdminOrgScope';
import { AdminPageHeader } from '@/components/admin/AdminPageHeader';
import { InviteLinkButton } from '@/components/organizations/InviteLinkButton';
import { OrgScopeEmptyState } from '@/components/admin/OrgScopeEmptyState';
import { FilterBar, FilterBarActions, FilterField } from '@/components/admin/FilterBar';
import {
  organizationsApi,
  OrganizationMember,
  OrganizationMemberRole,
} from '@/lib/api/endpoints/organizations';
import { downloadCsvRows } from '@/lib/csv';
import { useScrollToFieldErrors } from '@/lib/forms/useScrollToFieldErrors';
import { mapEmailFieldError } from '@/lib/forms/mapAuthFieldErrors';
import { filterRowsBySearch, paginateRows, sortRows } from '@/lib/clientList';
import { useToast } from '@/contexts/ToastContext';

export default function AdminMembersPage() {
  const t = useTranslations('SuperAdmin.members');
  const tc = useTranslations('Common');
  const { activeOrg } = useActiveOrg();
  const { lockedOrgId, showOrgPicker } = useAdminOrgScope();
  const [organizationId, setOrganizationId] = useState('');
  const [members, setMembers] = useState<OrganizationMember[]>([]);
  const [email, setEmail] = useState('');
  const [role, setRole] = useState<OrganizationMemberRole>('GM');
  const [emailError, setEmailError] = useState('');
  const [formError, setFormError] = useState('');
  const [loading, setLoading] = useState(false);
  const [search, setSearch] = useState('');
  const [roleFilter, setRoleFilter] = useState('');
  const [sort, setSort] = useState('name');
  const [skip, setSkip] = useState(0);
  const [pageSize, setPageSize] = useState(25);
  const [addOpen, setAddOpen] = useState(false);
  const [passwordResetMember, setPasswordResetMember] = useState<OrganizationMember | null>(
    null
  );
  const [passwordResetLoading, setPasswordResetLoading] = useState(false);
  const { showSuccess, showError } = useToast();

  useEffect(() => {
    if (lockedOrgId) setOrganizationId(lockedOrgId);
  }, [lockedOrgId]);

  const refreshMembers = useCallback(() => {
    if (!organizationId) return;
    void organizationsApi.listMembers(organizationId).then((r) => {
      if (r.data) setMembers(r.data);
    });
  }, [organizationId]);

  useEffect(() => {
    refreshMembers();
  }, [refreshMembers]);

  const roleOptions: { value: OrganizationMemberRole; label: string }[] = [
    { value: 'ADMIN', label: t('roleAdmin') },
    { value: 'GM', label: t('roleGm') },
    { value: 'MEMBER', label: t('roleMember') },
  ];

  const roleFilterOptions = [{ value: '', label: t('allRoles') }, ...roleOptions];

  useScrollToFieldErrors(emailError);

  const closeAddModal = () => {
    setAddOpen(false);
    setEmailError('');
    setFormError('');
    setEmail('');
    setRole('GM');
  };

  const openAddModal = () => {
    setEmailError('');
    setFormError('');
    setAddOpen(true);
  };

  const addMember = async () => {
    setFormError('');
    if (!organizationId || !email.trim()) {
      setEmailError(t('emailRequired'));
      return;
    }
    setEmailError('');
    setLoading(true);
    const res = await organizationsApi.addMember(organizationId, {
      email: email.trim(),
      role,
    });
    setLoading(false);
    if (res.error) {
      const mapped = mapEmailFieldError(res.error.message);
      setEmailError(mapped.email ?? '');
      setFormError(mapped.form ?? (mapped.email ? '' : res.error.message));
      return;
    }
    showSuccess(
      res.data?.invited
        ? t('inviteSent', { email: res.data.email })
        : t('memberAdded', { email: res.data?.email ?? email.trim() })
    );
    closeAddModal();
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

  const confirmMemberPasswordReset = async () => {
    if (!passwordResetMember || !organizationId) return;
    setPasswordResetLoading(true);
    const res = await organizationsApi.sendMemberPasswordReset(
      organizationId,
      passwordResetMember.user_id
    );
    setPasswordResetLoading(false);
    if (res.error) {
      showError(res.error.message);
    } else {
      showSuccess(t('passwordResetSent'));
    }
    setPasswordResetMember(null);
  };

  const filteredMembers = useMemo(() => {
    let rows = filterRowsBySearch(
      members,
      search,
      (m) => `${m.full_name ?? ''} ${m.email} ${m.role}`
    );
    if (roleFilter) rows = rows.filter((m) => m.role === roleFilter);
    return sortRows(rows, sort, (m, key) => {
      if (key === 'email') return m.email;
      if (key === 'role') return m.role;
      return m.full_name || m.email;
    });
  }, [members, search, roleFilter, sort]);

  const memberRows = useMemo(
    () => paginateRows(filteredMembers, skip, pageSize),
    [filteredMembers, skip, pageSize]
  );

  const columns = useMemo((): DataGridColumn<OrganizationMember>[] => {
    return [
      {
        id: 'name',
        header: t('colName'),
        sortable: true,
        sortKey: 'name',
        cell: (m) => (
          <div>
            <p className="font-medium text-slate-900 dark:text-white">{m.full_name || m.email}</p>
            <p className="text-sm text-slate-600 dark:text-slate-400">{m.email}</p>
            {m.invite_pending && (
              <span className="mt-1 inline-block rounded bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-800 dark:bg-amber-900/40 dark:text-amber-200">
                {t('invitePending')}
              </span>
            )}
          </div>
        ),
      },
      {
        id: 'role',
        header: t('role'),
        sortable: true,
        sortKey: 'role',
        cell: (m) =>
          m.role === 'ADMIN' ? (
            <span className="text-sm text-slate-600">{t('roleAdmin')}</span>
          ) : (
            <Select
              value={m.role}
              onChange={(e) => updateRole(m.user_id, e.target.value as OrganizationMemberRole)}
              options={roleOptions}
              aria-label={t('role')}
            />
          ),
      },
      {
        id: 'actions',
        header: t('colActions'),
        cell: (m) => (
          <div className="flex flex-wrap gap-3 items-center">
            <label className="flex items-center gap-2 text-sm text-slate-700 dark:text-slate-300">
              <input
                type="checkbox"
                checked={m.role === 'ADMIN' || Boolean(m.can_collect_payments)}
                disabled={m.role === 'ADMIN'}
                onChange={(e) => void toggleCollectPayments(m.user_id, e.target.checked)}
                className="h-4 w-4 rounded border-slate-300"
              />
              {t('canCollectPayments')}
            </label>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setPasswordResetMember(m)}
            >
              {t('sendPasswordReset')}
            </Button>
            {m.role !== 'ADMIN' ? (
              <Button variant="ghost" size="sm" onClick={() => void removeMember(m.user_id)}>
                {t('remove')}
              </Button>
            ) : null}
          </div>
        ),
      },
    ];
  }, [t, roleOptions]);

  return (
    <div className="space-y-6">
      <AdminPageHeader
        title={t('title')}
        actions={activeOrg?.slug ? <InviteLinkButton slug={activeOrg.slug} /> : null}
      />

      {showOrgPicker && !organizationId ? <OrgScopeEmptyState /> : null}

      {organizationId && (
        <>
          <Card className="p-4 space-y-4">
            <FilterBar>
              <FilterField size="search">
                <Input
                  label={t('search')}
                  placeholder={t('searchPlaceholder')}
                  value={search}
                  onChange={(e) => {
                    setSearch(e.target.value);
                    setSkip(0);
                  }}
                />
              </FilterField>
              <FilterField size="select">
                <Select
                  label={t('role')}
                  value={roleFilter}
                  onChange={(e) => {
                    setRoleFilter(e.target.value);
                    setSkip(0);
                  }}
                  options={roleFilterOptions}
                />
              </FilterField>
              <FilterBarActions>
                <div className="flex w-full flex-wrap gap-2 sm:w-auto sm:justify-end">
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    className="min-h-[44px] whitespace-nowrap"
                    onClick={() =>
                      downloadCsvRows(
                        ['name', 'email', 'role', 'can_collect_payments'],
                        filteredMembers.map((m) => [
                          m.full_name || '',
                          m.email,
                          m.role,
                          m.role === 'ADMIN' || Boolean(m.can_collect_payments),
                        ]),
                        'members.csv'
                      )
                    }
                  >
                    {t('downloadCsv')}
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    className="min-h-[44px] whitespace-nowrap"
                    onClick={openAddModal}
                  >
                    {t('addMember')}
                  </Button>
                </div>
              </FilterBarActions>
            </FilterBar>
            <DataGrid
              columns={columns}
              rows={memberRows}
              rowKey={(m) => m.membership_id}
              sort={sort}
              onSortChange={(s) => {
                setSort(s);
                setSkip(0);
              }}
              total={filteredMembers.length}
              skip={skip}
              pageSize={pageSize}
              onPageChange={setSkip}
              onPageSizeChange={(size) => {
                setPageSize(size);
                setSkip(0);
              }}
              emptyMessage={t('empty')}
              previousLabel={tc('previous')}
              nextLabel={tc('next')}
            />
          </Card>

          <Modal
            isOpen={addOpen}
            onClose={closeAddModal}
            title={t('addMember')}
            footer={
              <div className="flex justify-end gap-3">
                <Button type="button" variant="ghost" onClick={closeAddModal} disabled={loading}>
                  {tc('cancel')}
                </Button>
                <Button type="button" onClick={() => void addMember()} disabled={loading} isLoading={loading}>
                  {t('add')}
                </Button>
              </div>
            }
          >
            <div className="space-y-4">
              <Input
                name="member-email"
                label={t('email')}
                value={email}
                error={emailError || undefined}
                onChange={(e) => {
                  setEmailError('');
                  setEmail(e.target.value);
                }}
                type="email"
                autoComplete="email"
                helperText={emailError ? undefined : t('addMemberHint')}
              />
              <Select
                name="member-role"
                label={t('role')}
                value={role}
                onChange={(e) => setRole(e.target.value as OrganizationMemberRole)}
                options={roleOptions}
              />
              {formError ? <p className="text-red-600 text-sm">{formError}</p> : null}
            </div>
          </Modal>

          <ConfirmDialog
            isOpen={!!passwordResetMember}
            onClose={() => setPasswordResetMember(null)}
            onConfirm={() => void confirmMemberPasswordReset()}
            title={t('confirmPasswordResetTitle')}
            message={t('confirmPasswordResetMessage', {
              name:
                passwordResetMember?.full_name || passwordResetMember?.email || '',
            })}
            confirmLabel={t('sendPasswordReset')}
            cancelLabel={tc('cancel')}
            isLoading={passwordResetLoading}
          />
        </>
      )}
    </div>
  );
}