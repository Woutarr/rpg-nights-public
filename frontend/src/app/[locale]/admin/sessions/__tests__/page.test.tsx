import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import AdminSessionsPage from '../page';
import { nightsApi } from '@/lib/api/endpoints/nights';

const futureStart = new Date(Date.now() + 7 * 24 * 60 * 60 * 1000).toISOString();

const publishedRow = {
  id: 'table-1',
  title: 'D&D Night',
  status: 'PUBLISHED',
  organization_id: 'o1',
  organization_name: 'Club',
  organization_timezone: 'Europe/Amsterdam',
  occurrence_starts_at: futureStart,
  occurrence_ends_at: futureStart,
  host_user_id: 'host-1',
  host_name: 'Alice',
  confirmed_count: 1,
  paid_count: 0,
  can_restore: false,
  viewer_role: 'HOST' as const,
};

const detailWithPlayer = {
  ...publishedRow,
  description: '<p>Hi</p>',
  language: 'en',
  host: { user_id: 'host-1', display_name: 'Alice', paid: null },
  confirmed_players: [
    {
      user_id: 'u1',
      display_name: 'Bob',
      paid: false,
      booking_id: 'b1',
    },
  ],
  can_restore: false,
};

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
  useLocale: () => 'en',
}));

jest.mock('@/i18n/routing', () => ({
  Link: ({ children, href }: { children: React.ReactNode; href: string }) => (
    <a href={href}>{children}</a>
  ),
}));

jest.mock('@/hooks/useAdminOrgScope', () => ({
  useAdminOrgScope: () => ({
    isSuperAdmin: true,
    showOrgPicker: true,
    activeOrganizationId: null,
  }),
}));

jest.mock('@/contexts/ToastContext', () => ({
  useToast: () => ({ showSuccess: jest.fn(), showError: jest.fn() }),
}));

jest.mock('@/lib/api', () => ({
  organizationsApi: { listAdmin: jest.fn().mockResolvedValue({ data: [] }) },
}));

jest.mock('@/lib/api/endpoints/organizations', () => ({
  organizationsApi: { listAdmin: jest.fn().mockResolvedValue({ data: [] }) },
}));

jest.mock('@/lib/api/endpoints/nights', () => ({
  nightsApi: {
    listAdminHistory: jest.fn(),
    getHistoryDetail: jest.fn(),
    updateAdminTablePayments: jest.fn(),
    setAdminTableStatus: jest.fn(),
    adminRemoveBooking: jest.fn(),
  },
}));

const mockList = nightsApi.listAdminHistory as jest.Mock;
const mockDetail = nightsApi.getHistoryDetail as jest.Mock;
const mockPayments = nightsApi.updateAdminTablePayments as jest.Mock;

describe('AdminSessionsPage', () => {
  beforeEach(() => {
    mockList.mockClear();
    mockDetail.mockClear();
    mockPayments.mockClear();
    mockList.mockResolvedValue({ data: { items: [publishedRow], total: 1 } });
    mockDetail.mockResolvedValue({ data: detailWithPlayer });
    mockPayments.mockResolvedValue({
      data: { ...detailWithPlayer, status: 'PUBLISHED' },
    });
  });

  it('renders grid and selects row to show paid pill', async () => {
    render(<AdminSessionsPage />);
    const cells = await screen.findAllByText('D&D Night');
    fireEvent.click(cells[0]);
    await waitFor(() => {
      expect(mockDetail).toHaveBeenCalledWith('table-1');
    });
    expect(await screen.findByRole('button', { name: 'unpaid' })).toBeInTheDocument();
  });

  it('opens status change confirm when a new status is chosen', async () => {
    render(<AdminSessionsPage />);
    const cells = await screen.findAllByText('D&D Night');
    fireEvent.click(cells[0]);
    await waitFor(() => expect(mockDetail).toHaveBeenCalled());
    const statusMenuBtn = await screen.findByRole('button', { name: /statuses\.PUBLISHED/ });
    fireEvent.click(statusMenuBtn);
    const menuItem = await screen.findByRole('button', { name: 'statuses.SESSION_COMPLETED' });
    fireEvent.click(menuItem);
    expect(screen.getByText('statusChangeTitle')).toBeInTheDocument();
  });

  it('does not refetch the grid when toggling a payment pill', async () => {
    render(<AdminSessionsPage />);
    const cells = await screen.findAllByText('D&D Night');
    fireEvent.click(cells[0]);
    await waitFor(() => expect(mockDetail).toHaveBeenCalledTimes(1));
    const unpaid = await screen.findByRole('button', { name: 'unpaid' });
    fireEvent.click(unpaid);
    await waitFor(() => expect(mockPayments).toHaveBeenCalled());
    expect(mockList).toHaveBeenCalledTimes(1);
    expect(mockDetail).toHaveBeenCalledTimes(1);
    expect(await screen.findByRole('button', { name: 'paid' })).toBeInTheDocument();
  });
});