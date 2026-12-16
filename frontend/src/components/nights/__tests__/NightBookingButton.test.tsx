import { render, screen } from '@testing-library/react';
import { NightBookingButton } from '../NightBookingButton';
import type { NightBooking, NightTable } from '@/lib/api/endpoints/nights';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
}));

jest.mock('@/i18n/routing', () => ({
  Link: ({ children, href }: { children: React.ReactNode; href: string }) => (
    <a href={href}>{children}</a>
  ),
}));

const baseTable: NightTable = {
  id: 't1',
  occurrence_id: 'o1',
  room_table_id: 'r1',
  game_system_id: 'g1',
  created_by_user_id: 'host-1',
  title: 'Test',
  language: 'en',
  max_players: 4,
  status: 'PUBLISHED',
  confirmed_count: 1,
  waitlist_count: 0,
};

describe('NightBookingButton', () => {
  it('shows login link for guests', () => {
    render(<NightBookingButton table={baseTable} isAuthenticated={false} />);
    expect(screen.getByRole('link')).toHaveAttribute('href', '/auth/login');
  });

  it('shows book when seats available', () => {
    render(
      <NightBookingButton table={baseTable} isAuthenticated onBook={jest.fn()} />
    );
    expect(screen.getByText('bookSeat')).toBeInTheDocument();
  });

  it('shows full when waitlist disabled', () => {
    render(
      <NightBookingButton
        table={{
          ...baseTable,
          confirmed_count: 4,
          waitlist_enabled: false,
        }}
        isAuthenticated
        onBook={jest.fn()}
      />
    );
    expect(screen.getByText('full')).toBeInTheDocument();
  });

  it('shows waitlist when full', () => {
    render(
      <NightBookingButton
        table={{ ...baseTable, confirmed_count: 4, max_waitlist: 99 }}
        isAuthenticated
        onBook={jest.fn()}
      />
    );
    expect(screen.getByText('joinWaitlist')).toBeInTheDocument();
  });

  it('shows full when waitlist is at capacity', () => {
    render(
      <NightBookingButton
        table={{
          ...baseTable,
          confirmed_count: 4,
          waitlist_count: 2,
          max_waitlist: 2,
        }}
        isAuthenticated
        onBook={jest.fn()}
      />
    );
    expect(screen.getByText('full')).toBeInTheDocument();
  });

  it('hides book for host', () => {
    render(
      <NightBookingButton
        table={baseTable}
        isAuthenticated
        currentUserId="host-1"
      />
    );
    expect(screen.getByText('youAreHost')).toBeInTheDocument();
  });

  describe('age-limited table without a birth date', () => {
    const ageTable = { ...baseTable, min_age: 18 };

    it.each([
      ['minimum age', ageTable],
      ['maximum age', { ...baseTable, max_age: 17 }],
      ['full table with a waitlist', { ...ageTable, confirmed_count: 4 }],
    ])('sends the player to account settings (%s)', (_name, table) => {
      render(
        <NightBookingButton table={table} isAuthenticated hasBirthDate={false} />
      );
      expect(screen.getByText('birthDateRequired')).toBeInTheDocument();
      expect(
        screen.getByRole('link', { name: 'goToAccountSettings' })
      ).toHaveAttribute('href', '/my/settings');
      expect(screen.queryByText('bookSeat')).not.toBeInTheDocument();
      expect(screen.queryByText('joinWaitlist')).not.toBeInTheDocument();
    });

    it('keeps the book button when the birth date is filled in', () => {
      render(<NightBookingButton table={ageTable} isAuthenticated hasBirthDate />);
      expect(screen.getByText('bookSeat')).toBeInTheDocument();
      expect(screen.queryByText('birthDateRequired')).not.toBeInTheDocument();
    });

    it('keeps the book button when the table has no age limit', () => {
      render(
        <NightBookingButton table={baseTable} isAuthenticated hasBirthDate={false} />
      );
      expect(screen.getByText('bookSeat')).toBeInTheDocument();
    });

    it('still lets an already booked player cancel', () => {
      render(
        <NightBookingButton
          table={ageTable}
          isAuthenticated
          hasBirthDate={false}
          userBooking={{ id: 'b1', status: 'CONFIRMED' } as NightBooking}
        />
      );
      expect(screen.getByText('cancelBooking', { selector: 'button' })).toBeInTheDocument();
      expect(screen.queryByText('birthDateRequired')).not.toBeInTheDocument();
    });
  });
});
