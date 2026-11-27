import { render, screen } from '@testing-library/react';
import { DiscordIntegrationCard } from '../DiscordIntegrationCard';
import { messagingApi } from '@/lib/api/endpoints/messaging';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => {
    const map: Record<string, string> = {
      title: 'Discord',
      description: 'Discord hook',
      enabled: 'Enable',
      save: 'Save',
      loading: 'Loading',
      webhooksList: 'Webhooks',
      'status.NOT_CONNECTED': 'Not connected',
    };
    return map[key] ?? key;
  },
}));

jest.mock('@/lib/api/endpoints/messaging', () => ({
  messagingApi: {
    getDiscordIntegration: jest.fn(),
    listDiscordWebhooks: jest.fn(),
    updateDiscordIntegration: jest.fn(),
    createDiscordWebhook: jest.fn(),
    deleteDiscordWebhook: jest.fn(),
    testDiscordIntegration: jest.fn(),
  },
}));

describe('DiscordIntegrationCard', () => {
  beforeEach(() => {
    (messagingApi.getDiscordIntegration as jest.Mock).mockResolvedValue({
      data: {
        enabled: false,
        status: 'NOT_CONNECTED',
        has_webhook: true,
        webhook_count: 1,
      },
    });
    (messagingApi.listDiscordWebhooks as jest.Mock).mockResolvedValue({
      data: [
        {
          id: 'wh-1',
          label: 'Announcements',
          masked_url: 'https://discord.com/api/webhooks/••••5678/••••',
        },
      ],
    });
  });

  it('renders webhook labels from the list API', async () => {
    render(<DiscordIntegrationCard organizationId="org-1" />);
    expect((await screen.findAllByText('Announcements')).length).toBeGreaterThan(0);
    expect(screen.getByRole('checkbox', { name: 'Enable' })).not.toBeDisabled();
  });
});