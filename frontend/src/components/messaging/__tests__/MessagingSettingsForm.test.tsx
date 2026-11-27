import { render, screen } from '@testing-library/react';
import { MessagingSettingsForm } from '../MessagingSettingsForm';
import { messagingApi } from '@/lib/api/endpoints/messaging';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
}));

jest.mock('@/lib/api/endpoints/messaging', () => ({
  messagingApi: {
    getSettings: jest.fn(),
    updateSettings: jest.fn(),
  },
}));

describe('MessagingSettingsForm', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('renders language checkboxes after load', async () => {
    (messagingApi.getSettings as jest.Mock).mockResolvedValue({
      data: {
        message_lang_en: true,
        message_lang_nl: false,
        local_send_time: '15:00:00',
        schedule_enabled: true,
        timezone: 'Europe/Amsterdam',
      },
    });
    render(<MessagingSettingsForm organizationId="org-1" />);
    expect(await screen.findByText('languageEn')).toBeInTheDocument();
    expect(screen.getByText('languageNl')).toBeInTheDocument();
  });
});