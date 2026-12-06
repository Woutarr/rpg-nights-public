'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { useTranslations } from 'next-intl';
import { organizationsApi, Organization } from '@/lib/api/endpoints/organizations';
import { AdminPageHeader } from '@/components/admin/AdminPageHeader';
import { OrgScopeEmptyState } from '@/components/admin/OrgScopeEmptyState';
import { AppDiceIcon } from '@/components/layout/AppDiceIcon';
import { OrgHeaderIcon } from '@/components/layout/OrgHeaderIcon';
import { Button, Card, Input, Select } from '@/components/ui';
import { TIMEZONE_OPTIONS } from '@/lib/timezones';
import { useAdminOrgScope } from '@/hooks/useAdminOrgScope';
import { useActiveOrg } from '@/contexts/ActiveOrgContext';
import { useAuth } from '@/contexts/AuthContext';
import { useToast } from '@/contexts/ToastContext';
import { apiErrorMessage } from '@/lib/api/client';

export default function AdminOrganizationSettingsPage() {
  const t = useTranslations('SuperAdmin.orgSettings');
  const tOrg = useTranslations('SuperAdmin.organizations');
  const tc = useTranslations('Common');
  const { showOrgPicker, lockedOrgId } = useAdminOrgScope();
  const { setActiveOrgBySlug } = useActiveOrg();
  const { refreshUser } = useAuth();
  const { showError, showSuccess } = useToast();
  const inputRef = useRef<HTMLInputElement>(null);

  const [org, setOrg] = useState<Organization | null>(null);
  const [nameDraft, setNameDraft] = useState('');
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [savingTimezone, setSavingTimezone] = useState(false);
  const [savingProfile, setSavingProfile] = useState(false);
  const [savingWaitlist, setSavingWaitlist] = useState(false);
  const [waitlistDraft, setWaitlistDraft] = useState('99');
  const [togglingPublic, setTogglingPublic] = useState(false);

  const load = useCallback(async () => {
    if (!lockedOrgId) {
      setOrg(null);
      setNameDraft('');
      setWaitlistDraft('99');
      setLoading(false);
      return;
    }
    setLoading(true);
    const res = await organizationsApi.get(lockedOrgId);
    setLoading(false);
    if (res.error) {
      showError(apiErrorMessage(res.error));
      return;
    }
    const data = res.data ?? null;
    setOrg(data);
    setNameDraft(data?.name ?? '');
    setWaitlistDraft(String(data?.max_waitlist ?? 99));
  }, [lockedOrgId, showError]);

  useEffect(() => {
    load();
  }, [load]);

  const profileDirty = org ? nameDraft.trim() !== org.name : false;
  const waitlistValue = Number.parseInt(waitlistDraft, 10);
  const waitlistDirty =
    org != null &&
    Number.isFinite(waitlistValue) &&
    waitlistValue !== (org.max_waitlist ?? 99);

  const onFileChosen = async (file: File | undefined) => {
    if (!file || !lockedOrgId) return;
    setUploading(true);
    const res = await organizationsApi.uploadIcon(lockedOrgId, file);
    setUploading(false);
    if (res.error) {
      showError(apiErrorMessage(res.error));
      return;
    }
    showSuccess(t('uploaded'));
    setOrg(res.data);
    void refreshUser();
  };

  const removeIcon = async () => {
    if (!lockedOrgId) return;
    setUploading(true);
    const res = await organizationsApi.deleteIcon(lockedOrgId);
    setUploading(false);
    if (res.error) {
      showError(apiErrorMessage(res.error));
      return;
    }
    showSuccess(t('removed'));
    setOrg(res.data);
    void refreshUser();
  };

  const saveProfile = async () => {
    if (!org || !profileDirty) return;
    const trimmed = nameDraft.trim();
    if (!trimmed) {
      showError(t('nameRequired'));
      return;
    }
    setSavingProfile(true);
    const previousSlug = org.slug;
    const res = await organizationsApi.updateProfile(org.id, { name: trimmed });
    setSavingProfile(false);
    if (res.error) {
      showError(apiErrorMessage(res.error));
      return;
    }
    if (res.data) {
      setOrg(res.data);
      setNameDraft(res.data.name);
      if (res.data.slug !== previousSlug) {
        setActiveOrgBySlug(res.data.slug);
        await refreshUser();
      }
    }
    showSuccess(t('profileSaved'));
  };

  const saveWaitlist = async () => {
    if (!org || !waitlistDirty) return;
    if (!Number.isFinite(waitlistValue) || waitlistValue < 0 || waitlistValue > 99) {
      showError(t('waitlistInvalid'));
      return;
    }
    setSavingWaitlist(true);
    const res = await organizationsApi.updateWaitlist(org.id, waitlistValue);
    setSavingWaitlist(false);
    if (res.error) {
      showError(apiErrorMessage(res.error));
      return;
    }
    if (res.data) {
      setOrg(res.data);
      setWaitlistDraft(String(res.data.max_waitlist ?? 99));
    }
    showSuccess(t('waitlistSaved'));
  };

  const saveTimezone = async (timezone: string) => {
    if (!org || org.timezone === timezone) return;
    setSavingTimezone(true);
    const res = await organizationsApi.updateTimezone(org.id, timezone);
    setSavingTimezone(false);
    if (res.error) {
      showError(apiErrorMessage(res.error));
      return;
    }
    if (res.data) setOrg(res.data);
  };

  const togglePublic = async () => {
    if (!org) return;
    setTogglingPublic(true);
    const next = !org.is_public;
    const res = await organizationsApi.updatePublicFlag(org.id, next);
    setTogglingPublic(false);
    if (res.error) {
      showError(apiErrorMessage(res.error));
      return;
    }
    if (res.data) {
      setOrg(res.data);
      showSuccess(next ? tOrg('public') : tOrg('private'));
    }
  };

  if (showOrgPicker || !lockedOrgId) {
    return (
      <div className="space-y-6">
        <AdminPageHeader title={t('title')} description={t('description')} />
        <OrgScopeEmptyState />
      </div>
    );
  }

  return (
    <div className="space-y-6 max-w-lg">
      <AdminPageHeader title={t('title')} description={t('description')} />

      <Card className="p-6 space-y-4">
        <h2 className="text-sm font-semibold text-slate-900 dark:text-white">{t('publicProfileTitle')}</h2>
        <p className="text-sm" style={{ color: 'var(--color-text-secondary)' }}>
          {t('publicProfileHint')}
        </p>
        <Input
          label={tOrg('name')}
          value={nameDraft}
          onChange={(e) => setNameDraft(e.target.value)}
          disabled={loading || !org}
        />
        <Button
          type="button"
          disabled={loading || savingProfile || !org || !profileDirty}
          isLoading={savingProfile}
          onClick={() => void saveProfile()}
        >
          {tc('save')}
        </Button>
      </Card>

      <Card className="p-6 space-y-4">
        <h2 className="text-sm font-semibold text-slate-900 dark:text-white">{t('iconTitle')}</h2>
        <p className="text-sm" style={{ color: 'var(--color-text-secondary)' }}>
          {t('hint')}
        </p>

        <div className="flex items-center gap-4">
          {org?.icon_url ? (
            <OrgHeaderIcon src={org.icon_url} alt={org.name} />
          ) : (
            <div className="flex items-center gap-3">
              <AppDiceIcon seed={org?.id} />
              <span className="text-sm" style={{ color: 'var(--color-text-secondary)' }}>
                {t('noIcon')}
              </span>
            </div>
          )}
        </div>

        <input
          ref={inputRef}
          type="file"
          accept="image/png,image/jpeg,image/webp"
          className="hidden"
          onChange={(e) => {
            const file = e.target.files?.[0];
            void onFileChosen(file);
            e.target.value = '';
          }}
        />

        <div className="flex flex-wrap gap-3">
          <Button
            type="button"
            disabled={uploading || loading}
            onClick={() => inputRef.current?.click()}
          >
            {org?.icon_url ? t('replace') : t('upload')}
          </Button>
          {org?.icon_url ? (
            <Button
              type="button"
              variant="ghost"
              disabled={uploading}
              onClick={() => void removeIcon()}
            >
              {t('remove')}
            </Button>
          ) : null}
        </div>
      </Card>

      <Card className="p-6 space-y-4">
        <h2 className="text-sm font-semibold text-slate-900 dark:text-white">{t('waitlistTitle')}</h2>
        <p className="text-sm" style={{ color: 'var(--color-text-secondary)' }}>
          {t('waitlistHint')}
        </p>
        <Input
          label={t('waitlistLabel')}
          type="number"
          min={0}
          max={99}
          value={waitlistDraft}
          onChange={(e) => setWaitlistDraft(e.target.value)}
          disabled={loading || !org}
        />
        <Button
          type="button"
          disabled={loading || savingWaitlist || !org || !waitlistDirty}
          isLoading={savingWaitlist}
          onClick={() => void saveWaitlist()}
        >
          {tc('save')}
        </Button>
      </Card>

      <Card className="p-6 space-y-4">
        <h2 className="text-sm font-semibold text-slate-900 dark:text-white">{t('timezoneTitle')}</h2>
        <Select
          label={tOrg('timezone')}
          value={org?.timezone ?? 'Europe/Amsterdam'}
          onChange={(e) => void saveTimezone(e.target.value)}
          options={[...TIMEZONE_OPTIONS]}
          disabled={loading || savingTimezone || !org}
        />
      </Card>

      <Card className="p-6 space-y-4">
        <h2 className="text-sm font-semibold text-slate-900 dark:text-white">{t('visibilityTitle')}</h2>
        <p className="text-sm" style={{ color: 'var(--color-text-secondary)' }}>
          {t('visibilityHint')}
        </p>
        <p className="text-sm font-medium text-slate-800 dark:text-slate-200">
          {org?.is_public ? tOrg('public') : tOrg('private')}
        </p>
        <Button
          type="button"
          variant={org?.is_public ? 'ghost' : 'primary'}
          disabled={loading || togglingPublic || !org}
          isLoading={togglingPublic}
          onClick={() => void togglePublic()}
        >
          {org?.is_public ? tOrg('makePrivate') : tOrg('makePublic')}
        </Button>
      </Card>
    </div>
  );
}