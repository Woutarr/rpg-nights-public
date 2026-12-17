import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import AdminMessagingLogPage from '../page';
import { messagingApi } from '@/lib/api/endpoints/messaging';

const mockUseAdminOrgScope = jest.fn();

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string, vars?: Record<string, unknown>) =>
    vars ? `${key}:${Object.values(vars).join('/')}` : key,
  useLocale: () => 'en',
}));

jest.mock('@/hooks/useAdminOrgScope', () => ({
  useAdminOrgScope: () => mockUseAdminOrgScope(),
}));

jest.mock('@/components/admin/OrgScopeEmptyState', () => ({
  OrgScopeEmptyState: () => <p>pick-an-org</p>,
}));

jest.mock('@/lib/api/endpoints/messaging', () => ({
  messagingApi: { listRuns: jest.fn() },
}));

const listRuns = messagingApi.listRuns as jest.Mock;

const discordFailed = {
  id: 'r1',
  message_type: 'NEW_TABLES',
  channel: 'DISCORD',
  run_local_date: '2026-12-17',
  window_start: '2026-12-17T14:00:00Z',
  window_end: '2026-12-17T15:26:00Z',
  table_ids: [],
  outcome: 'FAILED',
  error: 'render failed: boom',
  created_at: '2026-12-17T15:26:00Z',
  parts: ['New tables tonight'],
  parts_sent: 0,
  attempts: 2,
  next_attempt_at: null,
  is_test: false,
};

beforeEach(() => {
  jest.clearAllMocks();
  mockUseAdminOrgScope.mockReturnValue({ lockedOrgId: 'org-1', showOrgPicker: false });
});

describe('AdminMessagingLogPage', () => {
  it('shows an empty state when nothing was sent', async () => {
    listRuns.mockResolvedValue({ data: { items: [], total: 0, organization_timezone: 'UTC' } });
    render(<AdminMessagingLogPage />);
    expect(await screen.findByText('empty')).toBeInTheDocument();
  });

  it('shows a load error instead of the empty state when the request fails', async () => {
    listRuns.mockResolvedValue({ error: { message: 'Forbidden' } });
    render(<AdminMessagingLogPage />);
    expect(await screen.findByText('loadError')).toBeInTheDocument();
    expect(screen.queryByText('empty')).not.toBeInTheDocument();
  });

  it('lists runs with channel, outcome and error', async () => {
    listRuns.mockResolvedValue({
      data: { items: [discordFailed], total: 1, organization_timezone: 'Europe/Amsterdam' },
    });
    render(<AdminMessagingLogPage />);
    expect(await screen.findByText('render failed: boom')).toBeInTheDocument();
    const table = screen.getByRole('table');
    expect(within(table).getByText('channels.DISCORD')).toBeInTheDocument();
    expect(within(table).getByText('outcomes.FAILED')).toBeInTheDocument();
  });

  it('refetches with the chosen channel filter', async () => {
    listRuns.mockResolvedValue({ data: { items: [], total: 0, organization_timezone: 'UTC' } });
    render(<AdminMessagingLogPage />);
    await waitFor(() => expect(listRuns).toHaveBeenCalledTimes(1));
    fireEvent.change(screen.getByLabelText('filterChannel'), { target: { value: 'DISCORD' } });
    await waitFor(() =>
      expect(listRuns).toHaveBeenLastCalledWith(
        'org-1',
        expect.objectContaining({ channel: 'DISCORD', offset: 0 })
      )
    );
  });

  it('opens the detail panel with the message text on row click', async () => {
    listRuns.mockResolvedValue({
      data: { items: [discordFailed], total: 1, organization_timezone: 'UTC' },
    });
    render(<AdminMessagingLogPage />);
    fireEvent.click(await screen.findByText('render failed: boom'));
    expect(screen.getByText('New tables tonight')).toBeInTheDocument();
  });

  it('asks super admins in all-orgs mode to pick an organisation', () => {
    mockUseAdminOrgScope.mockReturnValue({ lockedOrgId: '', showOrgPicker: true });
    render(<AdminMessagingLogPage />);
    expect(screen.getByText('pick-an-org')).toBeInTheDocument();
    expect(listRuns).not.toHaveBeenCalled();
  });
});
