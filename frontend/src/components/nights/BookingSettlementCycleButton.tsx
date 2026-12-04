'use client';

import { Badge } from '@/components/ui';
import {
  nextSettlement,
  settlementFromFlags,
  type BookingSettlement,
} from '@/lib/bookingSettlement';

type Props = {
  paid?: boolean | null;
  noShow?: boolean | null;
  disabled?: boolean;
  labels: Record<BookingSettlement, string>;
  onChange: (settlement: BookingSettlement) => void;
};

export function BookingSettlementCycleButton({
  paid,
  noShow,
  disabled,
  labels,
  onChange,
}: Props) {
  const state = settlementFromFlags(paid, noShow);
  const variant =
    state === 'paid' ? 'success' : state === 'no_show' ? 'warning' : 'default';

  return (
    <button
      type="button"
      disabled={disabled}
      className="rounded-full focus:outline-none focus-visible:ring-2 focus-visible:ring-ludis-primary disabled:opacity-50"
      onClick={() => onChange(nextSettlement(state))}
    >
      <Badge
        variant={variant}
        size="sm"
        className="cursor-pointer hover:opacity-90"
      >
        {labels[state]}
      </Badge>
    </button>
  );
}