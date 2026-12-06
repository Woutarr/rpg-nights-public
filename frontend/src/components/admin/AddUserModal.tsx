'use client';

import { FormEvent, useState } from 'react';
import { useScrollToFieldErrors } from '@/lib/forms/useScrollToFieldErrors';
import { mapEmailFieldError } from '@/lib/forms/mapAuthFieldErrors';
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
  const [emailError, setEmailError] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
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
    setEmailError(null);
    setFormError(null);
  };

  const handleClose = () => {
    reset();
    onClose();
  };

  useScrollToFieldErrors(emailError);

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setFormError(null);
    if (!email.trim()) {
      setEmailError(t('emailRequired'));
      return;
    }
    setEmailError(null);
    setSaving(true);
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
      const mapped = mapEmailFieldError(res.error.message);
      setEmailError(mapped.email ?? null);
      setFormError(mapped.form ?? (mapped.email ? null : res.error.message));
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
          name="adminInviteEmail"
          type="email"
          value={email}
          error={emailError ?? undefined}
          onChange={(e) => {
            setEmailError(null);
            setEmail(e.target.value);
          }}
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
        {formError ? (
          <p className="text-sm text-red-600 dark:text-red-400" role="alert">
            {formError}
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