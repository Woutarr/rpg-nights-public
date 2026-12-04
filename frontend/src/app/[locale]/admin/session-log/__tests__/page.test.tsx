import { render, screen, waitFor } from '@testing-library/react';
import AdminSessionLogPage from '../page';
import { nightsApi } from '@/lib/api/endpoints/nights';

const mockUseAdminOrgScope = jest.fn();

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string, vars?: Record<string, unknown>) => {
    if (vars && 'from' in vars && 'to' in vars) return `chart:${vars.from}-${vars.to}`;
    if (vars && 'total' in vars) return `${vars.from}-${vars.to}`;
    return key;
  },
}));

jest.mock('@/hooks/useAdminOrgScope', () => ({
  useAdminOrgScope: () => mockUseAdminOrgScope(),
}));

jest.mock('@/lib/api/endpoints/nights', () => ({
  nightsApi: {
    listAdminSessionEvents: jest.fn().mockResolvedValue({
      data: { items: [], total: 0 },
    }),
    getAdminSessionEventSummary: jest.fn().mockResolvedValue({
      data: {
        totals: {
          signups: 0,
          cancellations: 0,
          no_shows: 0,
          sessions_closed_unpaid: 0,
        },
        daily: [],
        weekly: [{ week_start: '2026-01-06', signups: 1, cancellations: 0, no_shows: 0, status_changes: 0 }],
        monthly: [],
        players: [
          {
            player_user_id: 'p1',
            player_name: 'Alice',
            signups: 1,
            cancellations: 0,
            no_shows: 0,
          },
        ],
      },
    }),
    downloadAdminSessionEventsCsv: jest.fn(),
  },
}));

const mockedListEvents = nightsApi.listAdminSessionEvents as jest.Mock;
const mockedSummary = nightsApi.getAdminSessionEventSummary as jest.Mock;

describe('AdminSessionLogPage', () => {
  beforeEach(() => {
    mockUseAdminOrgScope.mockReturnValue({ lockedOrgId: null, isAllOrganizations: true });
    mockedListEvents.mockClear();
    mockedSummary.mockClear();
  });

  it('shows org hint when no organisation is selected', () => {
    render(<AdminSessionLogPage />);
    expect(screen.getByText('selectOrgHint')).toBeInTheDocument();
  });

  it('loads summary without default dates and places date filters in the player section', async () => {
    mockUseAdminOrgScope.mockReturnValue({
      lockedOrgId: 'org-1',
      isAllOrganizations: false,
    });

    render(<AdminSessionLogPage />);

    await waitFor(() => {
      expect(mockedSummary).toHaveBeenCalledWith('org-1', undefined, undefined, undefined);
    });

    const dateSection = screen.getByTestId('session-log-date-filters');
    const playerSection = screen.getByTestId('session-log-player-section');
    const eventsSection = screen.getByTestId('session-log-events');

    expect(playerSection).toContainElement(dateSection);
    expect(eventsSection).toContainElement(screen.getByText('filterEvent'));
    expect(eventsSection).toContainElement(screen.getByText('sortBy'));
    expect(eventsSection).not.toContainElement(dateSection);
  });
});