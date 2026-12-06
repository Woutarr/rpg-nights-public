'use client';

import { useTranslations, useLocale } from 'next-intl';
import { ConfirmDialog } from '@/components/ui';
import { formatDate, formatTime } from '@/lib/utils';

interface DraftTableHoldDialogProps {
  isOpen: boolean;
  holdEndsAt: Date;
  organizationTimezone?: string;
  confirmLabel: string;
  onClose: () => void;
  onConfirm: () => void;
  isLoading?: boolean;
}

export function DraftTableHoldDialog({
  isOpen,
  holdEndsAt,
  organizationTimezone,
  confirmLabel,
  onClose,
  onConfirm,
  isLoading = false,
}: DraftTableHoldDialogProps) {
  const t = useTranslations('Nights');
  const locale = useLocale();

  const holdDate = formatDate(holdEndsAt, locale, organizationTimezone);
  const holdTime = formatTime(holdEndsAt, locale, organizationTimezone);

  return (
    <ConfirmDialog
      isOpen={isOpen}
      onClose={onClose}
      onConfirm={onConfirm}
      title={t('draftTableHoldTitle')}
      message={t('draftTableHoldMessage', { date: holdDate, time: holdTime })}
      confirmLabel={confirmLabel}
      cancelLabel={t('draftTableHoldBack')}
      variant="warning"
      isLoading={isLoading}
    />
  );
}