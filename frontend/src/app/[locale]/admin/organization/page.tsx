'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { useTranslations } from 'next-intl';
import { organizationsApi, Organization } from '@/lib/api/endpoints/organizations';
import { AdminPageHeader } from '@/components/admin/AdminPageHeader';
import { OrgScopeEmptyState } from '@/components/admin/OrgScopeEmptyState';
import { OrgHeaderIcon } from '@/components/layout/OrgHeaderIcon';
import { Button, Card } from '@/components/ui';
import { useAdminOrgScope } from '@/hooks/useAdminOrgScope';
import { useToast } from '@/contexts/ToastContext';
import { apiErrorMessage } from '@/lib/api/client';

export default function AdminOrganizationSettingsPage() {
  const t = useTranslations('SuperAdmin.orgSettings');
  const { showOrgPicker, lockedOrgId } = useAdminOrgScope();
  const { showError, showSuccess } = useToast();
  const inputRef = useRef<HTMLInputElement>(null);

  const [org, setOrg] = useState<Organization | null>(null);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);

  const load = useCallback(async () => {
    if (!lockedOrgId) {
      setOrg(null);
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
    setOrg(res.data ?? null);
  }, [lockedOrgId, showError]);

  useEffect(() => {
    load();
  }, [load]);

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
    window.location.reload();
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
    window.location.reload();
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
        <p className="text-sm" style={{ color: 'var(--color-text-secondary)' }}>
          {t('hint')}
        </p>

        <div className="flex items-center gap-4">
          {org?.icon_url ? (
            <OrgHeaderIcon src={org.icon_url} alt={org.name} />
          ) : (
            <span className="text-sm" style={{ color: 'var(--color-text-secondary)' }}>
              {t('noIcon')}
            </span>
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
    </div>
  );
}