import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import PaymentsPage from '../page';
import { nightsApi } from '@/lib/api/endpoints/nights';

const nightPayload = {
  organization_id: 'org-1',
  organization_timezone: 'Europe/Amsterdam',
  date: '2026-06-03',
  dates: [
    {
      date: '2026-06-03',
      starts_at: '2026-06-03T17:00:00+02:00',
    },
  ],
  sessions: [
    {
      night_table_id: 't1',
      title: 'D&D',
      host_name: 'Alice',
      status: 'PUBLISHED',
      confirmed_count: 1,
      paid_count: 0,
      players: [
        { booking_id: 'b1', display_name: 'Bob', paid: false, no_show: false },
      ],
    },
  ],
};

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string, vars?: Record<string, unknown>) =>
    vars ? `${key}:${JSON.stringify(vars)}` : key,
  useLocale: () => 'en',
}));

jest.mock('@/i18n/routing', () => ({
  useRouter: () => ({ replace: jest.fn() }),
}));

jest.mock('@/contexts/AuthContext', () => ({
  useAuth: () => ({
    isAuthenticated: true,
    isLoading: false,
  }),
}));

jest.mock('@/contexts/ActiveOrgContext', () => ({
  useActiveOrg: () => ({
    activeOrganizationId: 'org-1',
    isAllOrganizations: false,
    canCollectPayments: true,
  }),
}));

jest.mock('@/lib/api/endpoints/nights', () => ({
  nightsApi: {
    getPaymentsNight: jest.fn(),
    collectorUpdateTablePayments: jest.fn(),
  },
}));

const mockGet = nightsApi.getPaymentsNight as jest.Mock;
const mockPay = nightsApi.collectorUpdateTablePayments as jest.Mock;

describe('PaymentsPage', () => {
  beforeEach(() => {
    mockGet.mockReset();
    mockPay.mockReset();
    mockGet.mockResolvedValue({ data: nightPayload });
    mockPay.mockResolvedValue({
      data: {
        night_table_id: 't1',
        status: 'PUBLISHED',
        paid_count: 1,
        confirmed_count: 1,
        players: [{ booking_id: 'b1', display_name: 'Bob', paid: true }],
      },
    });
  });

  it('sets a fully paid table back to unpaid', async () => {
    mockGet.mockResolvedValue({
      data: {
        ...nightPayload,
        sessions: [
          {
            ...nightPayload.sessions[0],
            paid_count: 1,
            players: [{ booking_id: 'b1', display_name: 'Bob', paid: true }],
          },
        ],
      },
    });
    mockPay.mockResolvedValue({
      data: {
        night_table_id: 't1',
        status: 'PUBLISHED',
        paid_count: 0,
        confirmed_count: 1,
        players: [{ booking_id: 'b1', display_name: 'Bob', paid: false }],
      },
    });
    render(<PaymentsPage />);
    await waitFor(() => expect(screen.getByText('D&D')).toBeInTheDocument());
    fireEvent.click(screen.getByRole('button', { name: 'setTableUnpaid' }));
    await waitFor(() =>
      expect(mockPay).toHaveBeenCalledWith('t1', [
        { booking_id: 'b1', paid: false, no_show: false },
      ])
    );
  });

  it('toggles a player paid without refetching the night', async () => {
    render(<PaymentsPage />);
    await waitFor(() => expect(screen.getByText('D&D')).toBeInTheDocument());
    fireEvent.click(screen.getByText('expand'));
    fireEvent.click(screen.getByRole('button', { name: 'unpaid' }));
    await waitFor(() =>
      expect(mockPay).toHaveBeenCalledWith('t1', [
        { booking_id: 'b1', paid: true, no_show: false },
      ])
    );
    await waitFor(() => {
      expect(screen.getByText(/paidSummary/)).toHaveTextContent('1');
    });
  });
});