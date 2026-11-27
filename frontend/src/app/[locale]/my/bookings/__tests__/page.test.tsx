import { render, screen, waitFor } from '@testing-library/react';
import MyBookingsPage from '../page';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
}));

jest.mock('@/i18n/routing', () => ({
  useRouter: () => ({ push: jest.fn() }),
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
  useAuth: () => ({
    isLoading: false,
    isAuthenticated: true,
  }),
}));

jest.mock('@/lib/api/endpoints/nights', () => ({
  nightsApi: {
    listMyBookings: jest.fn().mockResolvedValue({
      data: [
        {
          id: 'b1',
          night_table_id: 't1',
          status: 'CONFIRMED',
          paid: false,
          table_title: 'D&D',
          occurrence_starts_at: new Date(Date.now() + 86400000).toISOString(),
          occurrence_ends_at: new Date(Date.now() + 90000000).toISOString(),
          organization_id: 'o1',
          organization_name: 'Club',
          organization_slug: 'club',
          organization_timezone: 'Europe/Amsterdam',
        },
      ],
    }),
    cancelBooking: jest.fn(),
  },
}));

describe('MyBookingsPage', () => {
  it('renders booking list', async () => {
    render(<MyBookingsPage />);
    await waitFor(() => expect(screen.getByText('D&D')).toBeInTheDocument());
  });
});