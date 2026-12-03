'use client';

import { FormEvent, useState } from 'react';
import { useTranslations, useLocale } from 'next-intl';
import { Button, Input, Modal } from '@/components/ui';
import { adminApi, AdminUserInviteCreate } from '@/lib/api/endpoints/admin';
import { Organization } from '@/lib/api/endpoints/organizations';
import {
  OrgMembershipEntry,
  UserOrganizationMembershipEditor,
} from '@/components/admin/UserOrganizationMembershipEditor';

interface AddUserModalProps {
  isOpen: boolean;
  onClose: () => void;
  organizations: Organization[];
  onCreated: () => void;
}

export function AddUserModal({
  isOpen,
  onClose,
  organizations,
  onCreated,
}: AddUserModalProps) {
  const t = useTranslations('SuperAdmin.userManagement');
  const tCommon = useTranslations('Common');
  const locale = useLocale();
  const [email, setEmail] = useState('');
  const [fullName, setFullName] = useState('');
  const [memberships, setMemberships] = useState<OrgMembershipEntry[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const roleLabels = {
    ADMIN: t('roleAdmin'),
    GM: t('roleGm'),
    MEMBER: t('roleMember'),
  };

  const reset = () => {
    setEmail('');
    setFullName('');
    setMemberships([]);
    setError(null);
  };

  const handleClose = () => {
    reset();
    onClose();
  };

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    if (!email.trim()) {
      setError(t('emailRequired'));
      return;
    }
    setSaving(true);
    setError(null);
    const payload: AdminUserInviteCreate = {
      email: email.trim(),
      full_name: fullName.trim() || undefined,
      locale,
      memberships: memberships.map((m) => ({
        organization_id: m.organizationId,
        role: m.role,
        can_collect_payments:
          m.role === 'ADMIN' ? false : Boolean(m.canCollectPayments),
      })),
    };
    const res = await adminApi.createUser(payload);
    setSaving(false);
    if (res.error) {
      setError(res.error.message);
      return;
    }
    reset();
    onCreated();
    onClose();
  };

  return (
    <Modal isOpen={isOpen} onClose={handleClose} title={t('addUserTitle')}>
      <form onSubmit={(e) => void onSubmit(e)} className="space-y-4">
        <Input
          label={t('email')}
          type="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          autoComplete="off"
        />
        <Input
          label={t('name')}
          value={fullName}
          onChange={(e) => setFullName(e.target.value)}
        />
        <UserOrganizationMembershipEditor
          organizations={organizations}
          value={memberships}
          onChange={setMemberships}
          roleLabels={roleLabels}
          selectOrganizationsLabel={t('selectOrganizations')}
          membershipRoleLabel={t('membershipRole')}
          disabled={saving}
        />
        {error ? (
          <p className="text-sm text-red-600 dark:text-red-400" role="alert">
            {error}
          </p>
        ) : null}
        <div className="flex justify-end gap-2">
          <Button type="button" variant="secondary" onClick={handleClose} disabled={saving}>
            {tCommon('cancel')}
          </Button>
          <Button type="submit" variant="primary" disabled={saving}>
            {saving ? t('inviting') : t('addUser')}
          </Button>
        </div>
      </form>
    </Modal>
  );
}