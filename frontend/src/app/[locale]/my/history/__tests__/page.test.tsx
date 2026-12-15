import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import MyHistoryPage from '../page';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
  useLocale: () => 'en',
}));

const mockReplace = jest.fn();
const mockPush = jest.fn();

jest.mock('@/i18n/routing', () => ({
  useRouter: () => ({ push: mockPush, replace: mockReplace }),
  Link: ({ children, href }: { children: React.ReactNode; href: string }) => (
    <a href={href}>{children}</a>
  ),
}));

jest.mock('@/contexts/ActiveOrgContext', () => ({
  useActiveOrg: () => ({
    activeOrganizationId: null,
    isAllOrganizations: true,
  }),
}));

jest.mock('@/contexts/AuthContext', () => ({
  useAuth: jest.fn(),
}));

jest.mock('@/lib/api/endpoints/nights', () => ({
  nightsApi: {
    listMyBookings: jest.fn().mockResolvedValue({
      data: [
        {
          id: 'b1',
          night_table_id: 't-up',
          status: 'CONFIRMED',
          paid: false,
          table_title: 'Upcoming D&D',
          occurrence_starts_at: new Date(Date.now() + 86400000).toISOString(),
          occurrence_ends_at: new Date(Date.now() + 90000000).toISOString(),
          organization_id: 'o1',
          organization_name: 'Club',
          organization_slug: 'club',
          organization_timezone: 'Europe/Amsterdam',
        },
      ],
    }),
    listPlayedHistory: jest.fn().mockResolvedValue({
      data: {
        total: 1,
        items: [
          {
            id: 't1',
            title: 'History row',
            status: 'COMPLETED',
            organization_id: 'o1',
            organization_name: 'Club',
            organization_timezone: 'Europe/Amsterdam',
            occurrence_starts_at: '2020-01-01T18:00:00Z',
            occurrence_ends_at: '2020-01-01T22:00:00Z',
            host_name: 'GM',
            confirmed_count: 3,
            viewer_role: 'PLAYER',
          },
        ],
      },
    }),
    listHostedHistory: jest.fn().mockResolvedValue({ data: { total: 0, items: [] } }),
    getHistoryDetail: jest.fn().mockResolvedValue({
      data: {
        id: 't1',
        title: 'History row',
        status: 'COMPLETED',
        organization_id: 'o1',
        organization_name: 'Club',
        organization_timezone: 'Europe/Amsterdam',
        occurrence_starts_at: '2020-01-01T18:00:00Z',
        occurrence_ends_at: '2020-01-01T22:00:00Z',
        host_name: 'GM',
        confirmed_count: 3,
        viewer_role: 'PLAYER',
        host: { user_id: 'u1', display_name: 'GM' },
        confirmed_players: [],
      },
    }),
    cancelBooking: jest.fn().mockResolvedValue({}),
  },
}));

import { useAuth } from '@/contexts/AuthContext';
import { nightsApi } from '@/lib/api/endpoints/nights';

const mockedUseAuth = useAuth as jest.Mock;
const mockedListPlayed = nightsApi.listPlayedHistory as jest.Mock;
const mockedListHosted = nightsApi.listHostedHistory as jest.Mock;
const mockedListBookings = nightsApi.listMyBookings as jest.Mock;
const mockedCancel = nightsApi.cancelBooking as jest.Mock;

describe('MyHistoryPage', () => {
  beforeEach(() => {
    mockReplace.mockClear();
    mockPush.mockClear();
    mockedListPlayed.mockClear();
    mockedListHosted.mockClear();
    mockedListBookings.mockClear();
    mockedCancel.mockClear();
    mockedListHosted.mockResolvedValue({ data: { total: 0, items: [] } });
    mockedUseAuth.mockReturnValue({
      isLoading: false,
      isAuthenticated: true,
      user: { global_role: 'USER' },
      orgMemberships: [{ role: 'MEMBER', organization_id: 'o1' }],
    });
  });

  it('redirects SUPER_ADMIN to admin and does not fetch history', async () => {
    mockedUseAuth.mockReturnValue({
      isLoading: false,
      isAuthenticated: true,
      user: { global_role: 'SUPER_ADMIN' },
      orgMemberships: [],
    });
    render(<MyHistoryPage />);
    await waitFor(() => expect(mockReplace).toHaveBeenCalledWith('/admin'));
    expect(mockedListBookings).not.toHaveBeenCalled();
  });

  it('shows upcoming bookings on the default tab', async () => {
    render(<MyHistoryPage />);
    await waitFor(() => expect(screen.getByText('Upcoming D&D')).toBeInTheDocument());
    expect(mockedListBookings).toHaveBeenCalled();
    expect(mockedListPlayed).not.toHaveBeenCalled();
  });

  it('hides hosted tab when hosted total is zero even for GM membership', async () => {
    mockedUseAuth.mockReturnValue({
      isLoading: false,
      isAuthenticated: true,
      user: { global_role: 'USER' },
      orgMemberships: [{ role: 'GM', organization_id: 'o1' }],
    });
    render(<MyHistoryPage />);
    await waitFor(() => expect(mockedListHosted).toHaveBeenCalled());
    expect(screen.queryByText('tabHosted')).not.toBeInTheDocument();
  });

  it('shows hosted tab when user has hosted sessions', async () => {
    mockedListHosted.mockResolvedValue({ data: { total: 2, items: [] } });
    render(<MyHistoryPage />);
    await waitFor(() => expect(screen.getByText('tabHosted')).toBeInTheDocument());
  });

  it('renders played history and shows detail when a row is selected', async () => {
    render(<MyHistoryPage />);
    await waitFor(() => expect(screen.getByText('Upcoming D&D')).toBeInTheDocument());
    fireEvent.click(screen.getByRole('button', { name: 'tabPlayed' }));
    await waitFor(() => expect(screen.getByText('History row')).toBeInTheDocument());
    fireEvent.click(screen.getByRole('button', { name: /History row/i }));
    await waitFor(() =>
      expect(screen.getAllByText('History row').length).toBeGreaterThan(1)
    );
  });

  it('omits paid label on upcoming booking when series payments are off', async () => {
    mockedListBookings.mockResolvedValueOnce({
      data: [
        {
          id: 'b2',
          night_table_id: 't-free',
          status: 'CONFIRMED',
          paid: true,
          player_payments_enabled: false,
          table_title: 'Free evening',
          occurrence_starts_at: new Date(Date.now() + 86400000).toISOString(),
          occurrence_ends_at: new Date(Date.now() + 90000000).toISOString(),
          organization_id: 'o1',
          organization_name: 'Club',
          organization_slug: 'club',
          organization_timezone: 'Europe/Amsterdam',
        },
      ],
    });
    render(<MyHistoryPage />);
    await waitFor(() => expect(screen.getByText('Free evening')).toBeInTheDocument());
    expect(screen.queryByText(/paid/)).not.toBeInTheDocument();
  });

  it('cancels an upcoming booking', async () => {
    render(<MyHistoryPage />);
    await waitFor(() => expect(screen.getByText('Upcoming D&D')).toBeInTheDocument());
    fireEvent.click(screen.getByRole('button', { name: 'cancelBooking' }));
    await waitFor(() => expect(screen.getByText('cancelTitle')).toBeInTheDocument());
    fireEvent.click(screen.getByRole('button', { name: 'confirm' }));
    await waitFor(() => expect(mockedCancel).toHaveBeenCalledWith('b1'));
  });
});