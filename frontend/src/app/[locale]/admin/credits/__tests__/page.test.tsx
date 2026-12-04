import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import AdminGmCreditsPage from '../page';

jest.mock('next-intl', () => ({
  useTranslations: (namespace: string) => (key: string, values?: Record<string, unknown>) => {
    if (key === 'pageSummary' && values) {
      return `${values.from}–${values.to} of ${values.total}`;
    }
    if (namespace === 'Common') {
      if (key === 'previous') return 'Previous';
      if (key === 'next') return 'Next';
    }
    return key;
  },
}));

jest.mock('@/hooks/useAdminOrgScope', () => ({
  useAdminOrgScope: () => ({
    showOrgPicker: false,
    lockedOrgId: 'org-1',
  }),
}));

const showError = jest.fn();
const showSuccess = jest.fn();

jest.mock('@/contexts/ToastContext', () => ({
  useToast: () => ({ showError, showSuccess }),
}));

jest.mock('@/lib/api/endpoints/gmCredits', () => ({
  gmCreditsApi: {
    adminOverview: jest.fn(),
    listAdminTransactions: jest.fn(),
  },
}));

import { gmCreditsApi } from '@/lib/api/endpoints/gmCredits';

const mockedOverview = gmCreditsApi.adminOverview as jest.Mock;
const mockedTransactions = gmCreditsApi.listAdminTransactions as jest.Mock;

describe('AdminGmCreditsPage', () => {
  beforeEach(() => {
    mockedTransactions.mockResolvedValue({
      data: {
        items: [
          {
            id: 'tx-1',
            kind: 'EARNED',
            amount: 2,
            created_at: '2026-01-15T12:00:00Z',
            user_name: 'Alice',
            user_email: 'alice@example.com',
            detail: 'Table Alpha',
            status: null,
          },
        ],
        total: 1,
      },
    });
    mockedOverview.mockResolvedValue({
      data: {
        organization_id: 'org-1',
        gm_credits_enabled: true,
        gm_credit_per_session: 1,
        pending_requested_count: 0,
        stores: [],
        redemptions: [],
        hosts: [
          {
            user_id: 'u1',
            full_name: 'Alice',
            email: 'alice@example.com',
            available: 5,
            reserved: 0,
            pending_requested_count: 0,
          },
        ],
      },
    });
  });

  it('renders host grid footer and download CSV', async () => {
    render(<AdminGmCreditsPage />);

    await waitFor(() => {
      expect(screen.getAllByText('Alice').length).toBeGreaterThan(0);
    });

    expect(screen.getAllByText('1–1 of 1').length).toBeGreaterThan(0);
    expect(screen.getAllByText('downloadCsv').length).toBeGreaterThan(0);
    expect(screen.getByText('historyTitle')).toBeInTheDocument();
    expect(screen.getByText('historyDateFrom')).toBeInTheDocument();
    expect(screen.getByText('historyDateTo')).toBeInTheDocument();

    fireEvent.change(screen.getByPlaceholderText('searchPlaceholder'), {
      target: { value: 'zzz' },
    });
    expect(screen.getAllByText('emptyHosts').length).toBeGreaterThan(0);
  });
});