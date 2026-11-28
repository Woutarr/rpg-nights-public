import { render, screen, waitFor } from '@testing-library/react';
import AdminHistoryPage from '../page';

jest.mock('next-intl', () => ({
  useTranslations:
    (ns: string) =>
    (key: string) =>
      (ns === 'SuperAdmin.history' ? `h.${key}` : key),
}));

jest.mock('@/hooks/useAdminOrgScope', () => ({
  useAdminOrgScope: () => ({
    isSuperAdmin: true,
    showOrgPicker: true,
    activeOrganizationId: null,
  }),
}));

jest.mock('@/lib/api', () => ({
  nightsApi: {
    listAdminHistory: jest.fn().mockResolvedValue({
      data: {
        total: 1,
        items: [
          {
            id: 't1',
            title: 'Admin history',
            status: 'ARCHIVED',
            organization_id: 'o1',
            organization_name: 'Club',
            organization_timezone: 'Europe/Amsterdam',
            occurrence_starts_at: '2020-01-01T18:00:00Z',
            occurrence_ends_at: '2020-01-01T22:00:00Z',
            host_name: 'GM',
            host_user_id: 'u1',
            confirmed_count: 2,
            paid_count: 1,
            viewer_role: 'HOST',
          },
        ],
      },
    }),
  },
}));

jest.mock('@/lib/api/endpoints/organizations', () => ({
  organizationsApi: {
    listAdmin: jest.fn().mockResolvedValue({ data: [] }),
  },
}));

jest.mock('@/components/nights/SessionHistoryDetailModal', () => ({
  SessionHistoryDetailModal: () => null,
}));

describe('AdminHistoryPage', () => {
  it('loads admin history grid', async () => {
    render(<AdminHistoryPage />);
    await waitFor(() => expect(screen.getByText('Admin history')).toBeInTheDocument());
  });
});