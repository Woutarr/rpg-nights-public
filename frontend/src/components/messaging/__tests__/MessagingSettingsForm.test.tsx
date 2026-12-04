import { render, screen } from '@testing-library/react';
import { MessagingSettingsForm } from '../MessagingSettingsForm';
import { messagingApi } from '@/lib/api/endpoints/messaging';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
}));

jest.mock('@/lib/api/endpoints/messaging', () => ({
  messagingApi: {
    getMessage: jest.fn(),
    updateMessage: jest.fn(),
    listDiscordWebhooks: jest.fn().mockResolvedValue({ data: [] }),
    listWhatsAppGroups: jest.fn().mockResolvedValue({ data: { candidates: [] } }),
    listTelegramChats: jest.fn().mockResolvedValue({ data: [] }),
  },
}));

describe('MessagingSettingsForm', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('renders language checkboxes after load', async () => {
    (messagingApi.getMessage as jest.Mock).mockResolvedValue({
      data: {
        message_type: 'OPEN_SEAT_DIGEST',
        label_key: 'openSeatDigest',
        description_key: 'openSeatDigestDescription',
        enabled: true,
        local_send_time: '15:00:00',
        channels: ['DISCORD'],
        languages: ['en'],
        timezone: 'Europe/Amsterdam',
      },
    });
    render(<MessagingSettingsForm organizationId="org-1" />);
    expect(await screen.findByText('languageEn')).toBeInTheDocument();
    expect(screen.getByText('languageNl')).toBeInTheDocument();
  });
});