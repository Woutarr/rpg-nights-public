import { render, screen, waitFor } from '@testing-library/react';
import MessagingOverviewPage from '../page';
import { messagingAdminApi } from '@/lib/api/endpoints/messaging_admin';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
}));

jest.mock('@/i18n/routing', () => ({
  useRouter: () => ({ push: jest.fn() }),
}));

jest.mock('@/contexts/AuthContext', () => ({
  useAuth: () => ({
    user: { global_role: 'SUPER_ADMIN' },
  }),
}));

jest.mock('@/contexts/ActiveOrgContext', () => ({
  useActiveOrg: () => ({ setActiveOrgBySlug: jest.fn() }),
}));

jest.mock('@/lib/api/endpoints/messaging_admin', () => ({
  messagingAdminApi: {
    overview: jest.fn(),
    requestSetup: jest.fn(),
    cancelSetup: jest.fn(),
    revoke: jest.fn(),
    optOutOverride: jest.fn(),
    updateTarget: jest.fn(),
  },
}));

describe('MessagingOverviewPage', () => {
  it('renders overview table', async () => {
    (messagingAdminApi.overview as jest.Mock).mockResolvedValue({
      data: [
        {
          organization_id: '1',
          organization_name: 'Club',
          organization_slug: 'club',
          timezone: 'Europe/Amsterdam',
          whatsapp_ui_status: 'NOT_CONFIGURED',
          discord_status: 'NOT_CONNECTED',
          discord_enabled: false,
        },
      ],
    });
    render(<MessagingOverviewPage />);
    await waitFor(() => {
      expect(screen.getByText('Club')).toBeInTheDocument();
    });
    expect(screen.getByText('title')).toBeInTheDocument();
  });
});