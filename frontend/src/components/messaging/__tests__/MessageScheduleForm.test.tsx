import { render, screen } from '@testing-library/react';
import { MessageScheduleForm } from '../MessageScheduleForm';
import { messagingApi } from '@/lib/api/endpoints/messaging';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string, vars?: Record<string, string>) => {
    if (vars?.time) return `${key}:${vars.time}`;
    if (vars?.weekday) return `${key}:${vars.weekday}`;
    return key;
  },
}));

jest.mock('@/i18n/routing', () => ({
  Link: ({ children }: { children: React.ReactNode }) => <a>{children}</a>,
}));

jest.mock('@/lib/api/endpoints/messaging', () => ({
  messagingApi: {
    getMessage: jest.fn(),
    listDiscordWebhooks: jest.fn().mockResolvedValue({ data: [] }),
    listWhatsAppGroups: jest.fn().mockResolvedValue({ data: { candidates: [] } }),
    listTelegramChats: jest.fn().mockResolvedValue({ data: [] }),
    updateMessage: jest.fn(),
  },
}));

const baseSchedule = {
  message_type: 'AVAILABLE_SESSIONS',
  label_key: 'availableSessions',
  description_key: 'availableSessionsDescription',
  schedule_kind: 'DIGEST',
  cadence_configurable: true,
  cadence: 'weekly',
  send_weekday: 2,
  enabled: true,
  local_send_time: '15:00:00',
  channels: ['DISCORD'],
  languages: ['en'],
  timezone: 'Europe/Amsterdam',
};

describe('MessageScheduleForm', () => {
  beforeEach(() => {
    (messagingApi.getMessage as jest.Mock).mockResolvedValue({ data: baseSchedule });
  });

  it('shows weekday select when cadence is weekly', async () => {
    render(<MessageScheduleForm organizationId="org-1" messageType="AVAILABLE_SESSIONS" />);
    expect(await screen.findByText('sendWeekday')).toBeInTheDocument();
  });

  it('hides cadence controls for day-before reminder', async () => {
    (messagingApi.getMessage as jest.Mock).mockResolvedValue({
      data: {
        ...baseSchedule,
        message_type: 'DAY_BEFORE_REMINDER',
        schedule_kind: 'DAY_BEFORE',
        cadence_configurable: false,
      },
    });
    render(<MessageScheduleForm organizationId="org-1" messageType="DAY_BEFORE_REMINDER" />);
    expect(await screen.findByText('dayBeforeHint')).toBeInTheDocument();
    expect(screen.queryByLabelText('cadence')).not.toBeInTheDocument();
  });

  it('tells same-named WhatsApp groups apart', async () => {
    (messagingApi.getMessage as jest.Mock).mockResolvedValue({
      data: { ...baseSchedule, channels: ['WHATSAPP'] },
    });
    const group = { name: 'Club', isCommunityAnnounce: true, selfIsAdmin: true };
    (messagingApi.listWhatsAppGroups as jest.Mock).mockResolvedValueOnce({
      data: {
        candidates: [
          { ...group, jid: '1@g.us', participantCount: 4 },
          { ...group, jid: '2@g.us', participantCount: 9 },
        ],
      },
    });
    render(<MessageScheduleForm organizationId="org-1" messageType="AVAILABLE_SESSIONS" />);
    expect(await screen.findAllByRole('option', { name: 'duplicateGroup' })).toHaveLength(2);
  });

  it('keeps the saved group visible while WhatsApp is disconnected', async () => {
    (messagingApi.getMessage as jest.Mock).mockResolvedValue({
      data: {
        ...baseSchedule,
        channels: ['WHATSAPP'],
        whatsapp_group_jid: '1@g.us',
        whatsapp_group_name: 'Club',
      },
    });
    (messagingApi.listWhatsAppGroups as jest.Mock).mockResolvedValueOnce({
      error: { message: 'Session not linked' },
    });
    render(<MessageScheduleForm organizationId="org-1" messageType="AVAILABLE_SESSIONS" />);

    const option = await screen.findByRole('option', { name: 'savedGroup' });
    expect(option).toHaveValue('1@g.us');
    expect(screen.getByLabelText('whatsappGroupTarget')).toHaveValue('1@g.us');
    expect(screen.getByText('whatsappDisconnected')).toBeInTheDocument();
  });
});
