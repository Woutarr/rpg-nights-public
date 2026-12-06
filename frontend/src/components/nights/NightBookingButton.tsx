'use client';

import { useState } from 'react';
import { useTranslations } from 'next-intl';
import { Button, ConfirmDialog } from '@/components/ui';
import { Link } from '@/i18n/routing';
import type { NightTable, NightBooking } from '@/lib/api/endpoints/nights';

interface NightBookingButtonProps {
  table: NightTable;
  userBooking?: NightBooking | null;
  isAuthenticated?: boolean;
  onBook?: () => Promise<void>;
  onCancelBooking?: () => Promise<void>;
  isLoading?: boolean;
  currentUserId?: string | null;
}

export function NightBookingButton({
  table,
  userBooking,
  isAuthenticated = false,
  onBook,
  onCancelBooking,
  isLoading = false,
  currentUserId,
}: NightBookingButtonProps) {
  const t = useTranslations('NightTable');
  const [showCancel, setShowCancel] = useState(false);

  const isHost = currentUserId && table.created_by_user_id === currentUserId;
  const available = (table.max_players ?? 0) - table.confirmed_count;
  const isFull = available <= 0;
  const canBook = table.status === 'PUBLISHED' && !isFull;
  const waitlistCap = table.max_waitlist;
  const waitlistFull =
    waitlistCap != null && table.waitlist_count >= waitlistCap;
  const canJoinWaitlist =
    table.status === 'PUBLISHED' &&
    isFull &&
    table.waitlist_enabled !== false &&
    !waitlistFull;

  if (table.status !== 'PUBLISHED') {
    return (
      <Button variant="secondary" disabled className="w-full sm:w-auto">
        {t('full')}
      </Button>
    );
  }

  if (isHost) {
    return (
      <Button variant="secondary" disabled className="w-full sm:w-auto">
        {t('youAreHost')}
      </Button>
    );
  }

  if (!isAuthenticated) {
    return (
      <Link href="/auth/login">
        <Button className="w-full sm:w-auto">{t('loginToBook')}</Button>
      </Link>
    );
  }

  if (userBooking?.status === 'CONFIRMED') {
    return (
      <>
        <Button
          variant="danger"
          className="w-full sm:w-auto"
          onClick={() => setShowCancel(true)}
          disabled={isLoading}
        >
          {t('cancelBooking')}
        </Button>
        <ConfirmDialog
          isOpen={showCancel}
          onClose={() => setShowCancel(false)}
          onConfirm={async () => {
            await onCancelBooking?.();
            setShowCancel(false);
          }}
          title={t('cancelBooking')}
          message={t('cancelBooking')}
          confirmLabel={t('cancelBooking')}
          isLoading={isLoading}
        />
      </>
    );
  }

  if (userBooking?.status === 'WAITING_LIST') {
    return (
      <>
        <Button
          variant="secondary"
          className="w-full sm:w-auto"
          onClick={() => setShowCancel(true)}
          disabled={isLoading}
        >
          {t('leaveWaitlist')}
        </Button>
        <ConfirmDialog
          isOpen={showCancel}
          onClose={() => setShowCancel(false)}
          onConfirm={async () => {
            await onCancelBooking?.();
            setShowCancel(false);
          }}
          title={t('leaveWaitlist')}
          message={t('leaveWaitlist')}
          confirmLabel={t('leaveWaitlist')}
          isLoading={isLoading}
        />
      </>
    );
  }

  if (canBook) {
    return (
      <Button className="w-full sm:w-auto" onClick={() => onBook?.()} disabled={isLoading}>
        {t('bookSeat')}
      </Button>
    );
  }

  if (canJoinWaitlist) {
    return (
      <Button
        variant="secondary"
        className="w-full sm:w-auto"
        onClick={() => onBook?.()}
        disabled={isLoading}
      >
        {t('joinWaitlist')}
      </Button>
    );
  }

  return (
    <Button variant="secondary" disabled className="w-full sm:w-auto">
      {t('full')}
    </Button>
  );
}
