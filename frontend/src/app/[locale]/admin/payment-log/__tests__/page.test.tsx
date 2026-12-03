import { render, screen, waitFor } from '@testing-library/react';
import AdminPaymentLogPage from '../page';
import { nightsApi } from '@/lib/api/endpoints/nights';

jest.mock('next-intl', () => ({
  useTranslations: (namespace: string) => (key: string, values?: Record<string, unknown>) => {
    if (key === 'pageSummary' && values) {
      return `${values.from}–${values.to} of ${values.total}`;
    }
    if (namespace === 'Common') {
      if (key === 'previous') return 'Previous';
      if (key === 'next') return 'Next';
      if (key === 'loading') return 'Loading...';
    }
    return key;
  },
}));

jest.mock('@/hooks/useAdminOrgScope', () => ({
  useAdminOrgScope: () => ({
    lockedOrgId: 'org-1',
    isAllOrganizations: false,
  }),
}));

jest.mock('@/lib/api/endpoints/nights', () => ({
  nightsApi: {
    listAdminPaymentLog: jest.fn(),
    downloadAdminPaymentLogCsv: jest.fn(),
  },
}));

const mockedListAdminPaymentLog = nightsApi.listAdminPaymentLog as jest.Mock;

describe('AdminPaymentLogPage', () => {
  beforeEach(() => {
    mockedListAdminPaymentLog.mockResolvedValue({
      data: {
        items: [
          {
            id: 'log-1',
            created_at: '2026-01-15T12:00:00Z',
            accepted_by_name: 'Admin User',
            accepted_by_email: 'admin@example.com',
            table_title: 'Table Alpha',
            player_name: 'Player One',
            paid: true,
            booking_id: 'booking-1',
          },
        ],
        total: 1,
      },
    });
  });

  it('shows page summary and pagination controls', async () => {
    render(<AdminPaymentLogPage />);

    await waitFor(() => {
      expect(screen.getByText('1–1 of 1')).toBeInTheDocument();
    });

    expect(screen.getByText('Previous')).toBeInTheDocument();
    expect(screen.getByText('Next')).toBeInTheDocument();
    expect(mockedListAdminPaymentLog).toHaveBeenCalledWith('org-1', {
      search: undefined,
      date_from: undefined,
      date_to: undefined,
      sort: '-created_at',
      skip: 0,
      limit: 50,
    });
    expect(screen.getByText('downloadCsv')).toBeInTheDocument();
  });
});