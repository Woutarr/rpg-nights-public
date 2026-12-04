'use client';

import { Badge } from '@/components/ui';
import {
  settlementFromFlags,
  type BookingSettlement,
} from '@/lib/bookingSettlement';

type Props = {
  paid?: boolean | null;
  noShow?: boolean | null;
  labels: Record<BookingSettlement, string>;
  className?: string;
};

export function BookingSettlementBadge({ paid, noShow, labels, className }: Props) {
  const state = settlementFromFlags(paid, noShow);
  const variant =
    state === 'paid' ? 'success' : state === 'no_show' ? 'warning' : 'default';
  return (
    <Badge variant={variant} size="sm" className={className}>
      {labels[state]}
    </Badge>
  );
}