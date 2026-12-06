import { render, screen } from '@testing-library/react';
import { NightBookingButton } from '../NightBookingButton';
import type { NightTable } from '@/lib/api/endpoints/nights';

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
});
