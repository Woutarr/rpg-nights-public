import { render, screen, waitFor } from '@testing-library/react';
import MyHistoryPage from '../page';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
}));

jest.mock('@/i18n/routing', () => ({
  useRouter: () => ({ push: jest.fn() }),
}));

jest.mock('@/contexts/AuthContext', () => ({
  useAuth: () => ({
    isLoading: false,
    isAuthenticated: true,
    user: { global_role: 'USER' },
    orgMemberships: [{ role: 'MEMBER', organization_id: 'o1' }],
  }),
}));

jest.mock('@/lib/api/endpoints/nights', () => ({
  nightsApi: {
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
  },
}));

jest.mock('@/components/nights/SessionHistoryDetailModal', () => ({
  SessionHistoryDetailModal: () => null,
}));

describe('MyHistoryPage', () => {
  it('renders played history', async () => {
    render(<MyHistoryPage />);
    await waitFor(() => expect(screen.getByText('History row')).toBeInTheDocument());
  });
});