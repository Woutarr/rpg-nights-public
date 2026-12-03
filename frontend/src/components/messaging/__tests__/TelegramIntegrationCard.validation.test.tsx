import { fireEvent, render, screen } from '@testing-library/react';
import { TelegramIntegrationCard } from '../TelegramIntegrationCard';
import { messagingApi } from '@/lib/api/endpoints/messaging';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => {
    const map: Record<string, string> = {
      title: 'Telegram',
      description: 'Telegram bot',
      enabled: 'Enable',
      save: 'Save',
      saveToken: 'Save token',
      loading: 'Loading',
      invalidToken: 'Invalid token',
      invalidChatId: 'Invalid chat id',
      labelRequired: 'Label required',
      addChatButton: 'Add',
      botToken: 'Bot token',
      chatIdLabel: 'Chat id',
      chatLabelName: 'Label',
      'status.NOT_CONNECTED': 'Not connected',
    };
    return map[key] ?? key;
  },
}));

jest.mock('@/lib/api/endpoints/messaging', () => ({
  messagingApi: {
    getTelegramIntegration: jest.fn(),
    listTelegramChats: jest.fn(),
    updateTelegramIntegration: jest.fn(),
    createTelegramChat: jest.fn(),
    deleteTelegramChat: jest.fn(),
    testTelegramIntegration: jest.fn(),
  },
}));

describe('TelegramIntegrationCard validation', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    (messagingApi.getTelegramIntegration as jest.Mock).mockResolvedValue({
      data: {
        enabled: false,
        status: 'NOT_CONNECTED',
        has_bot_token: true,
        masked_bot_token: '123:…abcd',
      },
    });
    (messagingApi.listTelegramChats as jest.Mock).mockResolvedValue({ data: [] });
  });

  it('shows client-side validation error for invalid chat id', async () => {
    render(<TelegramIntegrationCard organizationId="org-1" />);
    await screen.findByText('Telegram');
    fireEvent.change(screen.getByLabelText('Label'), {
      target: { value: 'Main group' },
    });
    fireEvent.change(screen.getByLabelText('Chat id'), {
      target: { value: 'not-a-number' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Add' }));
    expect(await screen.findByText('Invalid chat id')).toBeInTheDocument();
    expect(messagingApi.createTelegramChat).not.toHaveBeenCalled();
  });

  it('shows client-side validation error for invalid bot token', async () => {
    render(<TelegramIntegrationCard organizationId="org-1" />);
    await screen.findByText('Telegram');
    fireEvent.change(screen.getByLabelText('Bot token'), {
      target: { value: 'not-a-token' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Save token' }));
    expect(await screen.findByText('Invalid token')).toBeInTheDocument();
    expect(messagingApi.updateTelegramIntegration).not.toHaveBeenCalled();
  });
});