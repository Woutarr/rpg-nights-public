import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import { SessionHistoryDetail } from '../SessionHistoryDetail';
import { nightsApi } from '@/lib/api/endpoints/nights';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
  useLocale: () => 'en',
}));

jest.mock('@/lib/api/endpoints/nights', () => ({
  nightsApi: {
    getHistoryDetail: jest.fn(),
  },
}));

jest.mock('@/components/nights/RichTextContent', () => ({
  RichTextContent: ({ html }: { html: string }) => (
    <div data-testid="rich-text">{html}</div>
  ),
}));

const getHistoryDetail = nightsApi.getHistoryDetail as jest.Mock;

const baseDetail = {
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
  viewer_role: 'PLAYER' as const,
  host: { user_id: 'u1', display_name: 'GM' },
  confirmed_players: [{ user_id: 'u2', display_name: 'Player', paid: true }],
};

describe('SessionHistoryDetail', () => {
  beforeEach(() => {
    getHistoryDetail.mockReset();
  });

  it('shows placeholder when no session selected', () => {
    render(<SessionHistoryDetail nightTableId={null} showPayments={false} />);
    expect(screen.getByText('selectSession')).toBeInTheDocument();
  });

  it('hides paid badges when showPayments is false', async () => {
    getHistoryDetail.mockResolvedValue({ data: baseDetail });
    render(<SessionHistoryDetail nightTableId="t1" variant="personal" showPayments={false} />);
    await waitFor(() => expect(screen.getByText('Player')).toBeInTheDocument());
    expect(screen.queryByText('paid')).not.toBeInTheDocument();
  });

  it('shows paid badges when showPayments is true', async () => {
    getHistoryDetail.mockResolvedValue({
      data: { ...baseDetail, viewer_role: 'HOST' },
    });
    render(<SessionHistoryDetail nightTableId="t1" variant="admin" showPayments />);
    await waitFor(() => expect(screen.getByText('Player')).toBeInTheDocument());
    expect(screen.getByText('paid')).toBeInTheDocument();
  });

  it('shows organisation meta on personal and admin variants', async () => {
    getHistoryDetail.mockResolvedValue({ data: baseDetail });
    const { rerender } = render(
      <SessionHistoryDetail nightTableId="t1" variant="personal" showPayments={false} />
    );
    await waitFor(() => expect(screen.getByText('Club')).toBeInTheDocument());
    expect(screen.getByText('organization')).toBeInTheDocument();

    rerender(<SessionHistoryDetail nightTableId="t1" variant="admin" showPayments />);
    await waitFor(() => expect(screen.getByText('Player')).toBeInTheDocument());
    expect(screen.getByText('Club')).toBeInTheDocument();
  });

  it('hides payment controls when player_payments_enabled is false', async () => {
    getHistoryDetail.mockResolvedValue({
      data: {
        ...baseDetail,
        player_payments_enabled: false,
        confirmed_players: [
          { user_id: 'u2', display_name: 'Player', paid: null, booking_id: null },
        ],
      },
    });
    render(
      <SessionHistoryDetail nightTableId="t1" variant="admin" paymentMode="edit" />
    );
    await waitFor(() => expect(screen.getByText('Player')).toBeInTheDocument());
    expect(screen.queryByRole('button', { name: 'unpaid' })).not.toBeInTheDocument();
    expect(screen.queryByText('paid')).not.toBeInTheDocument();
  });

  it('shows editable paid checkbox in edit payment mode', async () => {
    getHistoryDetail.mockResolvedValue({
      data: {
        ...baseDetail,
        confirmed_players: [
          {
            user_id: 'u2',
            display_name: 'Player',
            paid: false,
            booking_id: 'booking-1',
          },
        ],
      },
    });
    render(
      <SessionHistoryDetail
        nightTableId="t1"
        variant="admin"
        paymentMode="edit"
        onPaymentChange={jest.fn()}
      />
    );
    await waitFor(() => expect(screen.getByRole('button', { name: 'unpaid' })).toBeInTheDocument());
  });

  it('renders compact when label and description with show more for long html', async () => {
    getHistoryDetail.mockResolvedValue({
      data: {
        ...baseDetail,
        description: '<p>' + 'A longer line of session copy.<br/>'.repeat(12) + '</p>',
      },
    });
    render(<SessionHistoryDetail nightTableId="t1" variant="personal" showPayments={false} />);
    await waitFor(() => expect(screen.getByTestId('rich-text')).toBeInTheDocument());
    expect(screen.getByText('when')).toBeInTheDocument();
    await waitFor(() => expect(screen.getByText('showMore')).toBeInTheDocument());
    fireEvent.click(screen.getByText('showMore'));
    expect(screen.getByText('showLess')).toBeInTheDocument();
  });
});