import { fireEvent, render, screen } from '@testing-library/react';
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
      invalidWebhook: 'Invalid URL',
      labelRequired: 'Label required',
      addWebhookButton: 'Add',
      webhookLabel: 'Webhook URL',
      webhookLabelName: 'Label',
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

describe('DiscordIntegrationCard validation', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    (messagingApi.getDiscordIntegration as jest.Mock).mockResolvedValue({
      data: {
        enabled: false,
        status: 'NOT_CONNECTED',
        has_webhook: false,
      },
    });
    (messagingApi.listDiscordWebhooks as jest.Mock).mockResolvedValue({ data: [] });
  });

  it('shows client-side validation error for invalid webhook', async () => {
    render(<DiscordIntegrationCard organizationId="org-1" />);
    await screen.findByText('Discord');
    fireEvent.change(screen.getByLabelText('Label'), {
      target: { value: 'Test channel' },
    });
    const urlInput = screen.getByLabelText('Webhook URL');
    fireEvent.change(urlInput, { target: { value: 'https://example.com/bad' } });
    fireEvent.click(screen.getByRole('button', { name: 'Add' }));
    expect(await screen.findByText('Invalid URL')).toBeInTheDocument();
    expect(messagingApi.createDiscordWebhook).not.toHaveBeenCalled();
  });
});