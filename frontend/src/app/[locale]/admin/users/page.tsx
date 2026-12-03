'use client';

import { useState, useEffect, useCallback, useMemo } from 'react';
import { useTranslations } from 'next-intl';
import { useSearchParams } from 'next/navigation';
import { useRouter } from '@/i18n/routing';
import { adminApi, AdminUser, GlobalRole } from '@/lib/api';
import { organizationsApi, Organization } from '@/lib/api/endpoints/organizations';
import { Card, Input, Select, Badge, Button, ConfirmDialog } from '@/components/ui';
import {
  OrgMembershipEntry,
  UserOrganizationMembershipEditor,
} from '@/components/admin/UserOrganizationMembershipEditor';
import { useToast } from '@/contexts/ToastContext';
import { useAuth } from '@/contexts/AuthContext';
import { AdminPageHeader } from '@/components/admin/AdminPageHeader';
import { AddUserModal } from '@/components/admin/AddUserModal';

const ROLES: GlobalRole[] = ['SUPER_ADMIN', 'USER'];

function entriesFromApi(
  data: {
    organization_id: string;
    role: OrgMembershipEntry['role'];
    can_collect_payments?: boolean;
  }[]
): OrgMembershipEntry[] {
  return data.map((m) => ({
    organizationId: m.organization_id,
    role: m.role,
    canCollectPayments: Boolean(m.can_collect_payments),
  }));
}

export default function AdminUsersPage() {
  const t = useTranslations('SuperAdmin.userManagement');
  const tRoles = useTranslations('SuperAdmin.globalRoles');
  const tCommon = useTranslations('Common');
  const searchParams = useSearchParams();
  const { showSuccess, showError } = useToast();
  const { user: currentUser } = useAuth();
  const router = useRouter();

  const [users, setUsers] = useState<AdminUser[]>([]);
  const [userTotal, setUserTotal] = useState(0);
  const [userPage, setUserPage] = useState(0);
  const pageSize = 25;
  const [organizations, setOrganizations] = useState<Organization[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [searchInput, setSearchInput] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [roleFilter, setRoleFilter] = useState<string>(searchParams.get('role') || '');
  const [statusFilter, setStatusFilter] = useState('');
  const [orgFilter, setOrgFilter] = useState('');
  const [showAddUser, setShowAddUser] = useState(false);
  const [userSort, setUserSort] = useState('name');
  const [downloadingCsv, setDownloadingCsv] = useState(false);

  const [roleChangeUser, setRoleChangeUser] = useState<AdminUser | null>(null);
  const [newRole, setNewRole] = useState<GlobalRole | null>(null);

  const [orgManageUser, setOrgManageUser] = useState<AdminUser | null>(null);
  const [orgMembershipDraft, setOrgMembershipDraft] = useState<OrgMembershipEntry[]>([]);

  const [statusChangeUser, setStatusChangeUser] = useState<AdminUser | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const roleLabels = useMemo(
    () => ({
      ADMIN: t('roleAdmin'),
      GM: t('roleGm'),
      MEMBER: t('roleMember'),
    }),
    [t]
  );

  useEffect(() => {
    const handle = setTimeout(() => setDebouncedSearch(searchInput.trim()), 300);
    return () => clearTimeout(handle);
  }, [searchInput]);

  useEffect(() => {
    setUserPage(0);
  }, [debouncedSearch, roleFilter, statusFilter, orgFilter, userSort]);

  const loadUsers = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    const params: {
      role?: GlobalRole;
      is_active?: boolean;
      q?: string;
      organization_id?: string;
      skip: number;
      limit: number;
      sort: string;
    } = {
      skip: userPage * pageSize,
      limit: pageSize,
      sort: userSort,
    };
    if (roleFilter) params.role = roleFilter as GlobalRole;
    if (statusFilter === 'active') params.is_active = true;
    if (statusFilter === 'inactive') params.is_active = false;
    if (debouncedSearch) params.q = debouncedSearch;
    if (orgFilter) params.organization_id = orgFilter;

    const response = await adminApi.listUsers(params);

    if (response.error) {
      setError(response.error.message);
    } else if (response.data) {
      setUsers(response.data.items);
      setUserTotal(response.data.total);
    }

    setIsLoading(false);
  }, [roleFilter, statusFilter, debouncedSearch, orgFilter, userPage, userSort]);

  const toggleUserSort = (key: 'name' | 'email') => {
    setUserSort((current) => {
      if (current === key) return `-${key}`;
      if (current === `-${key}`) return key;
      return key;
    });
  };

  const downloadCsv = async () => {
    setDownloadingCsv(true);
    try {
      await adminApi.downloadUsersCsv({
        role: roleFilter ? (roleFilter as GlobalRole) : undefined,
        is_active:
          statusFilter === 'active' ? true : statusFilter === 'inactive' ? false : undefined,
        q: debouncedSearch || undefined,
        organization_id: orgFilter || undefined,
        sort: userSort,
      });
    } finally {
      setDownloadingCsv(false);
    }
  };

  useEffect(() => {
    loadUsers();
  }, [loadUsers]);

  useEffect(() => {
    if (currentUser?.global_role !== 'SUPER_ADMIN') {
      router.push('/admin');
      return;
    }
    organizationsApi.listAdmin().then((r) => r.data && setOrganizations(r.data));
  }, [currentUser, router]);

  const orgOptions = useMemo(
    () => [
      { value: '', label: t('allOrganizations') },
      ...organizations.map((o) => ({ value: o.id, label: o.name })),
    ],
    [organizations, t]
  );

  const organizationSummary = (user: AdminUser) => {
    const orgs = user.organizations ?? [];
    if (orgs.length === 0) return null;
    if (orgs.length === 1) return orgs[0].organization_name;
    return `${orgs[0].organization_name} +${orgs.length - 1}`;
  };

  const isPendingInvite = (user: AdminUser) =>
    Boolean(user.invited_at && !user.email_verified && !user.last_login);

  const handleResendInvite = async (user: AdminUser) => {
    const res = await adminApi.resendInvite(user.id);
    if (res.error) {
      showError(res.error.message);
    } else {
      showSuccess(t('inviteResent'));
      void loadUsers();
    }
  };

  const handleRoleChange = (user: AdminUser, role: GlobalRole) => {
    if (role === user.global_role) return;
    setRoleChangeUser(user);
    setNewRole(role);
  };

  const confirmRoleChange = async () => {
    if (!roleChangeUser || !newRole) return;

    setIsSubmitting(true);
    const response = await adminApi.updateUserRole(roleChangeUser.id, newRole);
    setIsSubmitting(false);
    if (response.error) {
      showError(response.error.message);
    } else if (response.data) {
      setUsers((prev) =>
        prev.map((u) => (u.id === roleChangeUser.id ? response.data! : u))
      );
      showSuccess(t('roleUpdated'));
    }

    setRoleChangeUser(null);
    setNewRole(null);
  };

  const openOrgManage = async (user: AdminUser) => {
    setOrgManageUser(user);
    const res = await adminApi.getUserOrganizationMemberships(user.id);
    setOrgMembershipDraft(res.data ? entriesFromApi(res.data) : []);
  };

  const saveOrgMemberships = async () => {
    if (!orgManageUser) return;
    setIsSubmitting(true);
    const res = await adminApi.setUserOrganizationMemberships(
      orgManageUser.id,
      orgMembershipDraft.map((e) => ({
        organization_id: e.organizationId,
        role: e.role,
        can_collect_payments:
          e.role === 'ADMIN' ? false : Boolean(e.canCollectPayments),
      }))
    );
    setIsSubmitting(false);
    if (res.error) {
      showError(res.error.message);
      return;
    }
    showSuccess(t('organizationsSaved'));
    void loadUsers();
    setOrgManageUser(null);
    setOrgMembershipDraft([]);
  };

  const handleStatusToggle = (user: AdminUser) => {
    setStatusChangeUser(user);
  };

  const confirmStatusChange = async () => {
    if (!statusChangeUser) return;

    setIsSubmitting(true);
    const newStatus = !statusChangeUser.is_active;
    const response = await adminApi.updateUserStatus(statusChangeUser.id, newStatus);

    if (response.error) {
      showError(response.error.message);
    } else if (response.data) {
      setUsers((prev) =>
        prev.map((u) => (u.id === statusChangeUser.id ? response.data! : u))
      );
      showSuccess(t('statusUpdated'));
    }

    setIsSubmitting(false);
    setStatusChangeUser(null);
  };

  const roleOptions = [
    { value: '', label: t('allRoles') },
    ...ROLES.map((role) => ({ value: role, label: tRoles(role) })),
  ];

  const statusOptions = [
    { value: '', label: t('allStatuses') },
    { value: 'active', label: t('activeUsers') },
    { value: 'inactive', label: t('inactiveUsers') },
  ];

  if (error) {
    return (
      <Card>
        <Card.Content>
          <p style={{ color: 'var(--color-text-danger)' }}>{error}</p>
        </Card.Content>
      </Card>
    );
  }

  return (
    <div className="space-y-6">
      <AdminPageHeader
        title={t('title')}
        actions={
          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              variant="secondary"
              size="sm"
              disabled={downloadingCsv}
              onClick={() => void downloadCsv()}
            >
              {t('downloadCsv')}
            </Button>
            <Button variant="primary" onClick={() => setShowAddUser(true)}>
              {t('addUser')}
            </Button>
          </div>
        }
      />

      <div className="flex flex-col sm:flex-row gap-4 flex-wrap">
        <div className="flex-1 min-w-[12rem]">
          <Input
            placeholder={t('searchPlaceholder')}
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
          />
        </div>
        <div className="w-full sm:w-48">
          <Select
            options={orgOptions}
            value={orgFilter}
            onChange={(e) => setOrgFilter(e.target.value)}
            aria-label={t('organization')}
          />
        </div>
        <div className="w-full sm:w-48">
          <Select
            options={roleOptions}
            value={roleFilter}
            onChange={(e) => setRoleFilter(e.target.value)}
          />
        </div>
        <div className="w-full sm:w-48">
          <Select
            options={statusOptions}
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
          />
        </div>
      </div>

      <Card>
        <Card.Content className="p-0">
          {isLoading ? (
            <div className="p-6 space-y-4">
              {[1, 2, 3].map((i) => (
                <div
                  key={i}
                  className="h-12 rounded"
                  style={{ backgroundColor: 'var(--color-bg-secondary)' }}
                />
              ))}
            </div>
          ) : users.length === 0 ? (
            <div className="p-6 text-center">
              <p style={{ color: 'var(--color-text-muted)' }}>{t('noUsers')}</p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr
                    className="border-b"
                    style={{ borderColor: 'var(--color-border)' }}
                  >
                    <th className="text-left p-4 font-medium" style={{ color: 'var(--color-text-secondary)' }}>
                      <button type="button" className="hover:underline" onClick={() => toggleUserSort('name')}>
                        {t('name')}
                        {userSort === 'name' || userSort === '-name' ? (
                          <span className="ml-1">{userSort.startsWith('-') ? '↓' : '↑'}</span>
                        ) : null}
                      </button>
                    </th>
                    <th className="text-left p-4 font-medium" style={{ color: 'var(--color-text-secondary)' }}>
                      <button type="button" className="hover:underline" onClick={() => toggleUserSort('email')}>
                        {t('email')}
                        {userSort === 'email' || userSort === '-email' ? (
                          <span className="ml-1">{userSort.startsWith('-') ? '↓' : '↑'}</span>
                        ) : null}
                      </button>
                    </th>
                    <th className="text-left p-4 font-medium" style={{ color: 'var(--color-text-secondary)' }}>
                      {t('role')}
                    </th>
                    <th className="text-left p-4 font-medium" style={{ color: 'var(--color-text-secondary)' }}>
                      {t('organization')}
                    </th>
                    <th className="text-left p-4 font-medium" style={{ color: 'var(--color-text-secondary)' }}>
                      {t('status')}
                    </th>
                    <th className="text-left p-4 font-medium" style={{ color: 'var(--color-text-secondary)' }}>
                      {t('lastLogin')}
                    </th>
                    <th className="text-right p-4 font-medium" style={{ color: 'var(--color-text-secondary)' }}>
                      {t('actions')}
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {users.map((user) => (
                    <tr
                      key={user.id}
                      className="border-b last:border-0 hover:bg-slate-50 dark:hover:bg-slate-800/50"
                      style={{ borderColor: 'var(--color-border)' }}
                    >
                      <td className="p-4">
                        <span style={{ color: 'var(--color-text-primary)' }}>
                          {user.full_name || '-'}
                        </span>
                      </td>
                      <td className="p-4">
                        <span style={{ color: 'var(--color-text-secondary)' }}>
                          {user.email}
                        </span>
                        {isPendingInvite(user) ? (
                          <Badge variant="warning" className="ml-2">
                            {t('pendingInvite')}
                          </Badge>
                        ) : !user.email_verified ? (
                          <span className="ml-2 text-xs" style={{ color: 'var(--color-text-warning)' }}>
                            ({t('unverified')})
                          </span>
                        ) : null}
                      </td>
                      <td className="p-4">
                        <Select
                          options={ROLES.map((role) => ({
                            value: role,
                            label: tRoles(role),
                          }))}
                          value={user.global_role}
                          onChange={(e) =>
                            handleRoleChange(user, e.target.value as GlobalRole)
                          }
                          className="w-40"
                        />
                      </td>
                      <td className="p-4 text-sm" style={{ color: 'var(--color-text-secondary)' }}>
                        {user.id === currentUser?.id ? (
                          '—'
                        ) : (
                          <Button variant="ghost" size="sm" onClick={() => openOrgManage(user)}>
                            {(user.organizations?.length ?? 0) > 0
                              ? t('manageOrganizationsCount', {
                                  count: user.organizations?.length ?? 0,
                                })
                              : organizationSummary(user)
                                ? t('manageOrganizationsShort', {
                                    label: organizationSummary(user) ?? '',
                                  })
                                : t('manageOrganizations')}
                          </Button>
                        )}
                      </td>
                      <td className="p-4">
                        <Badge variant={user.is_active ? 'success' : 'danger'}>
                          {user.is_active ? t('active') : t('inactive')}
                        </Badge>
                      </td>
                      <td className="p-4">
                        <span style={{ color: 'var(--color-text-muted)' }}>
                          {user.last_login
                            ? new Date(user.last_login).toLocaleString()
                            : '-'}
                        </span>
                      </td>
                      <td className="p-4 text-right">
                        {user.id === currentUser?.id ? (
                          <span className="text-sm" style={{ color: 'var(--color-text-muted)' }}>
                            {t('currentUser')}
                          </span>
                        ) : (
                          <div className="flex flex-col items-end gap-1">
                            {isPendingInvite(user) ? (
                              <Button
                                variant="ghost"
                                size="sm"
                                onClick={() => void handleResendInvite(user)}
                              >
                                {t('resendInvite')}
                              </Button>
                            ) : null}
                            <Button
                              variant="ghost"
                              size="sm"
                              onClick={() => handleStatusToggle(user)}
                            >
                              {user.is_active ? t('deactivate') : t('activate')}
                            </Button>
                          </div>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card.Content>
      </Card>

      {userTotal > pageSize && (
        <div className="flex items-center justify-between text-sm">
          <span>
            {userPage * pageSize + 1}–{Math.min((userPage + 1) * pageSize, userTotal)} /{' '}
            {userTotal}
          </span>
          <div className="flex gap-2">
            <Button
              variant="secondary"
              size="sm"
              disabled={userPage === 0}
              onClick={() => setUserPage((p) => Math.max(0, p - 1))}
            >
              {tCommon('previous')}
            </Button>
            <Button
              variant="secondary"
              size="sm"
              disabled={(userPage + 1) * pageSize >= userTotal}
              onClick={() => setUserPage((p) => p + 1)}
            >
              {tCommon('next')}
            </Button>
          </div>
        </div>
      )}

      <ConfirmDialog
        isOpen={!!roleChangeUser && !!newRole}
        onClose={() => {
          setRoleChangeUser(null);
          setNewRole(null);
        }}
        onConfirm={confirmRoleChange}
        title={t('confirmRoleChangeTitle')}
        message={t('confirmRoleChangeMessage', {
          name: roleChangeUser?.full_name || roleChangeUser?.email || '',
          role: newRole ? tRoles(newRole) : '',
        })}
        confirmLabel={tCommon('save')}
        cancelLabel={tCommon('cancel')}
        isLoading={isSubmitting}
      />

      <ConfirmDialog
        isOpen={!!orgManageUser}
        onClose={() => {
          setOrgManageUser(null);
          setOrgMembershipDraft([]);
        }}
        onConfirm={saveOrgMemberships}
        title={t('organizationsModalTitle', {
          name: orgManageUser?.full_name || orgManageUser?.email || '',
        })}
        message={t('organizationsModalHint')}
        confirmLabel={tCommon('save')}
        cancelLabel={tCommon('cancel')}
        isLoading={isSubmitting}
      >
        <UserOrganizationMembershipEditor
          organizations={organizations}
          value={orgMembershipDraft}
          onChange={setOrgMembershipDraft}
          roleLabels={roleLabels}
          selectOrganizationsLabel={t('selectOrganizations')}
          membershipRoleLabel={t('membershipRole')}
          disabled={isSubmitting}
        />
      </ConfirmDialog>

      <AddUserModal
        isOpen={showAddUser}
        onClose={() => setShowAddUser(false)}
        organizations={organizations}
        onCreated={() => void loadUsers()}
      />

      <ConfirmDialog
        isOpen={!!statusChangeUser}
        onClose={() => setStatusChangeUser(null)}
        onConfirm={confirmStatusChange}
        title={
          statusChangeUser?.is_active
            ? t('confirmDeactivateTitle')
            : t('confirmActivateTitle')
        }
        message={
          statusChangeUser?.is_active
            ? t('confirmDeactivateMessage', {
                name: statusChangeUser?.full_name || statusChangeUser?.email || '',
              })
            : t('confirmActivateMessage', {
                name: statusChangeUser?.full_name || statusChangeUser?.email || '',
              })
        }
        confirmLabel={
          statusChangeUser?.is_active ? t('deactivate') : t('activate')
        }
        cancelLabel={tCommon('cancel')}
        variant={statusChangeUser?.is_active ? 'danger' : 'default'}
        isLoading={isSubmitting}
      />
    </div>
  );
}
