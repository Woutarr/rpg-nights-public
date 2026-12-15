'use client';

import { FormEvent, useState } from 'react';
import { useTranslations, useLocale } from 'next-intl';
import { Button, Input, Modal } from '@/components/ui';
import { adminApi, SuperAdminCreate } from '@/lib/api/endpoints/admin';
import { mapEmailFieldError } from '@/lib/forms/mapAuthFieldErrors';
import { useScrollToFieldErrors } from '@/lib/forms/useScrollToFieldErrors';

const MIN_PASSWORD_LENGTH = 8;

interface AddSuperAdminModalProps {
  isOpen: boolean;
  onClose: () => void;
  onCreated: () => void;
}

/**
 * Lets a SUPER_ADMIN create another SUPER_ADMIN with an initial password.
 * The new account must change that password on first login.
 */
export function AddSuperAdminModal({ isOpen, onClose, onCreated }: AddSuperAdminModalProps) {
  const t = useTranslations('SuperAdmin.userManagement');
  const tCommon = useTranslations('Common');
  const locale = useLocale();
  const [email, setEmail] = useState('');
  const [fullName, setFullName] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [emailError, setEmailError] = useState<string | null>(null);
  const [passwordError, setPasswordError] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const reset = () => {
    setEmail('');
    setFullName('');
    setPassword('');
    setConfirmPassword('');
    setEmailError(null);
    setPasswordError(null);
    setFormError(null);
  };

  const handleClose = () => {
    reset();
    onClose();
  };

  useScrollToFieldErrors(emailError ?? passwordError);

  const validate = (): boolean => {
    let valid = true;
    if (!email.trim()) {
      setEmailError(t('emailRequired'));
      valid = false;
    }
    if (password.length < MIN_PASSWORD_LENGTH) {
      setPasswordError(t('superAdminPasswordTooShort'));
      valid = false;
    } else if (password !== confirmPassword) {
      setPasswordError(t('superAdminPasswordMismatch'));
      valid = false;
    }
    return valid;
  };

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setFormError(null);
    setEmailError(null);
    setPasswordError(null);
    if (!validate()) {
      return;
    }
    setSaving(true);
    const payload: SuperAdminCreate = {
      email: email.trim(),
      full_name: fullName.trim() || undefined,
      locale,
      password,
    };
    const res = await adminApi.createSuperAdmin(payload);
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
    <Modal isOpen={isOpen} onClose={handleClose} title={t('addSuperAdminTitle')}>
      <form onSubmit={(e) => void onSubmit(e)} className="space-y-4" noValidate>
        <p className="text-sm text-slate-600 dark:text-slate-300">{t('superAdminHint')}</p>
        <Input
          label={t('email')}
          name="superAdminEmail"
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
          name="superAdminName"
          value={fullName}
          onChange={(e) => setFullName(e.target.value)}
        />
        <Input
          label={t('initialPassword')}
          name="superAdminPassword"
          type="password"
          value={password}
          error={passwordError ?? undefined}
          onChange={(e) => {
            setPasswordError(null);
            setPassword(e.target.value);
          }}
          autoComplete="new-password"
        />
        <Input
          label={t('confirmPassword')}
          name="superAdminPasswordConfirm"
          type="password"
          value={confirmPassword}
          onChange={(e) => {
            setPasswordError(null);
            setConfirmPassword(e.target.value);
          }}
          autoComplete="new-password"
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
            {saving ? t('creatingSuperAdmin') : t('addSuperAdmin')}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
