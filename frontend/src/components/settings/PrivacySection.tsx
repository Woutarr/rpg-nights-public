'use client';

import { useState } from 'react';
import { useTranslations, useLocale } from 'next-intl';
import { useAuth } from '@/contexts/AuthContext';
import { Button, Checkbox } from '@/components/ui';
import { userApi } from '@/lib/api/endpoints/user';
import { useToast } from '@/contexts/ToastContext';

export function PrivacySection() {
  const t = useTranslations('Settings');
  const locale = useLocale();
  const { user, refreshUser } = useAuth();
  const { showError, showSuccess } = useToast();
  const [exporting, setExporting] = useState(false);
  const [emailNotifications, setEmailNotifications] = useState(
    user?.email_notifications !== false
  );
  const [discussionEmailDefault, setDiscussionEmailDefault] = useState(
    user?.discussion_email_default !== false
  );

  const formatDate = (dateString: string | null) => {
    if (!dateString) return t('notAccepted');
    const date = new Date(dateString);
    return date.toLocaleDateString(locale, {
      year: 'numeric',
      month: 'long',
      day: 'numeric',
    });
  };

  return (
    <div className="space-y-6">
      {/* Privacy consent info */}
      <div className="p-4 rounded-lg border" style={{ borderColor: 'var(--color-border)' }}>
        <p className="text-sm" style={{ color: 'var(--color-text-secondary)' }}>
          {t('privacyAcceptedOn')}:{' '}
          <span className="font-medium" style={{ color: 'var(--color-text-primary)' }}>
            {formatDate(user?.privacy_accepted_at ?? null)}
          </span>
        </p>
      </div>

      <div className="space-y-3">
        <Checkbox
          id="booking-email-notifications"
          label={t('emailNotifications')}
          checked={emailNotifications}
          onChange={async (e) => {
            const checked = e.target.checked;
            setEmailNotifications(checked);
            const res = await userApi.updatePreferences({ email_notifications: checked });
            if (res.error) showError(res.error.message);
            else await refreshUser?.();
          }}
        />
        <Checkbox
          id="discussion-email-default"
          label={t('discussionEmailDefault')}
          checked={discussionEmailDefault}
          onChange={async (e) => {
            const checked = e.target.checked;
            setDiscussionEmailDefault(checked);
            const res = await userApi.updatePreferences({
              discussion_email_default: checked,
            });
            if (res.error) showError(res.error.message);
            else await refreshUser?.();
          }}
        />
      </div>

      <div className="space-y-2">
        <Button
          variant="secondary"
          className="w-full justify-center"
          isLoading={exporting}
          onClick={async () => {
            setExporting(true);
            const res = await userApi.exportMyData();
            if (res.error) showError(res.error.message);
            else if (res.data) {
              const blob = new Blob([JSON.stringify(res.data, null, 2)], {
                type: 'application/json',
              });
              const url = URL.createObjectURL(blob);
              const a = document.createElement('a');
              a.href = url;
              a.download = 'structura-ludis-export.json';
              a.click();
              URL.revokeObjectURL(url);
              showSuccess(t('exportDone'));
            }
            setExporting(false);
          }}
        >
          {t('downloadData')}
        </Button>
      </div>

      <div className="space-y-2">
        <Button
          variant="danger"
          className="w-full justify-center"
          onClick={async () => {
            const password = window.prompt(t('deleteAccountPassword'));
            if (!password) return;
            const res = await userApi.requestAccountDeletion(password);
            if (res.error) showError(res.error.message);
            else showSuccess(t('deleteAccountScheduled'));
          }}
        >
          {t('deleteAccount')}
        </Button>
      </div>
    </div>
  );
}
