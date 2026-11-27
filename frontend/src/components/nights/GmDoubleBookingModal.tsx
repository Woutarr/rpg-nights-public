'use client';

import { useTranslations } from 'next-intl';
import { Button, Modal } from '@/components/ui';

interface GmDoubleBookingModalProps {
  isOpen: boolean;
  onClose: () => void;
}

export function GmDoubleBookingModal({ isOpen, onClose }: GmDoubleBookingModalProps) {
  const t = useTranslations('Nights');

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={t('gmDoubleBookingTitle')}
      footer={
        <div className="flex justify-end">
          <Button onClick={onClose}>{t('gmDoubleBookingDismiss')}</Button>
        </div>
      }
    >
      <p className="text-slate-600 dark:text-slate-300">{t('gmDoubleBookingMessage')}</p>
    </Modal>
  );
}