export type BookingSettlement = 'paid' | 'unpaid' | 'no_show';

export function settlementFromFlags(
  paid?: boolean | null,
  noShow?: boolean | null
): BookingSettlement {
  if (noShow) return 'no_show';
  if (paid) return 'paid';
  return 'unpaid';
}

export function paymentItemFromSettlement(
  bookingId: string,
  settlement: BookingSettlement
) {
  return {
    booking_id: bookingId,
    paid: settlement === 'paid',
    no_show: settlement === 'no_show',
  };
}

export function nextSettlement(current: BookingSettlement): BookingSettlement {
  if (current === 'unpaid') return 'paid';
  if (current === 'paid') return 'no_show';
  return 'unpaid';
}