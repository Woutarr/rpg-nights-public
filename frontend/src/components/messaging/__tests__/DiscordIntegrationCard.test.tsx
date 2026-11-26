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
      'status.NOT_CONNECTED': 'Not connected',
      invalidWebhook: 'Invalid URL',
    };
    if (key.startsWith('status.')) {
      return map[key] ?? key;
    }
    return map[key] ?? key;
  },
}));

jest.mock('@/lib/api/endpoints/messaging', () => ({
  messagingApi: {
    getDiscordIntegration: jest.fn(),
    updateDiscordIntegration: jest.fn(),
    deleteDiscordWebhook: jest.fn(),
    testDiscordIntegration: jest.fn(),
  },
}));

describe('DiscordIntegrationCard', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('shows masked webhook and enables toggle when webhook stored', async () => {
    (messagingApi.getDiscordIntegration as jest.Mock).mockResolvedValue({
      data: {
        enabled: false,
        status: 'NOT_CONNECTED',
        has_webhook: true,
        masked_webhook: 'https://discord.com/api/webhooks/••••5678/••••',
      },
    });
    render(<DiscordIntegrationCard organizationId="org-1" />);
    expect(
      await screen.findByText('https://discord.com/api/webhooks/••••5678/••••')
    ).toBeInTheDocument();
    const checkbox = await screen.findByRole('checkbox', { name: 'Enable' });
    expect(checkbox).not.toBeDisabled();
  });
});