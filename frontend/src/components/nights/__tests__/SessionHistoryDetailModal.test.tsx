import { render, screen, waitFor } from '@testing-library/react';
import { SessionHistoryDetailModal } from '../SessionHistoryDetailModal';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
}));

jest.mock('@/lib/api/endpoints/nights', () => ({
  nightsApi: {
    getHistoryDetail: jest.fn().mockResolvedValue({
      data: {
        id: 't1',
        title: 'Past game',
        status: 'COMPLETED',
        organization_id: 'o1',
        organization_name: 'Club',
        organization_timezone: 'Europe/Amsterdam',
        occurrence_starts_at: '2020-01-01T18:00:00Z',
        occurrence_ends_at: '2020-01-01T22:00:00Z',
        host_name: 'GM',
        confirmed_count: 1,
        viewer_role: 'PLAYER',
        host: { user_id: 'u1', display_name: 'GM' },
        confirmed_players: [{ user_id: 'u2', display_name: 'Player', paid: null }],
      },
    }),
  },
}));

describe('SessionHistoryDetailModal', () => {
  it('hides paid column when paid is null', async () => {
    render(
      <SessionHistoryDetailModal nightTableId="t1" isOpen onClose={() => undefined} />
    );
    await waitFor(() => expect(screen.getByText('Player')).toBeInTheDocument());
    expect(screen.queryByText('paid')).not.toBeInTheDocument();
  });
});