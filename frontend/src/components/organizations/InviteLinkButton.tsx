'use client';

import { useLocale, useTranslations } from 'next-intl';
import { Button } from '@/components/ui';
import { buildInviteRegisterPath } from '@/lib/orgPaths';
import { useToast } from '@/contexts/ToastContext';

export function InviteLinkButton({ slug }: { slug: string }) {
  const locale = useLocale();
  const t = useTranslations('Org');
  const { showSuccess, showError } = useToast();

  const copyLink = async () => {
    const link = buildInviteRegisterPath(locale, slug);
    try {
      await navigator.clipboard.writeText(link);
      showSuccess(t('inviteCopied'));
    } catch {
      showError(t('inviteCopyFailed'));
    }
  };

  return (
    <Button variant="secondary" size="sm" onClick={copyLink}>
      {t('copyInviteLink')}
    </Button>
  );
}