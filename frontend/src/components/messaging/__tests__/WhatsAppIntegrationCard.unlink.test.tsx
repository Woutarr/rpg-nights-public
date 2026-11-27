import { fireEvent, render, screen } from '@testing-library/react';
import { WhatsAppIntegrationCard } from '../WhatsAppIntegrationCard';
import { messagingApi } from '@/lib/api/endpoints/messaging';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
}));

jest.mock('@/contexts/AuthContext', () => ({
  useAuth: () => ({
    user: { global_role: 'USER' },
    orgMemberships: [{ organization_id: 'org-1', role: 'ADMIN' }],
  }),
}));

jest.mock('@/lib/api/endpoints/messaging', () => ({
  messagingApi: {
    getWhatsAppIntegration: jest.fn(),
    acknowledgeWhatsAppDisclosure: jest.fn(),
    startWhatsAppLink: jest.fn(),
    getWhatsAppLinkStatus: jest.fn(),
    listWhatsAppGroups: jest.fn(),
    selectWhatsAppGroup: jest.fn(),
    updateWhatsAppIntegration: jest.fn(),
    testWhatsAppIntegration: jest.fn(),
    unlinkWhatsAppIntegration: jest.fn(),
  },
}));

describe('WhatsAppIntegrationCard unlink', () => {
  beforeEach(() => {
    (messagingApi.unlinkWhatsAppIntegration as jest.Mock).mockResolvedValue({
      data: { ui_status: 'REVOKED' },
    });
  });

  it('requires confirmation before unlink', async () => {
    (messagingApi.getWhatsAppIntegration as jest.Mock).mockResolvedValue({
      data: {
        enabled: true,
        status: 'CONNECTED',
        ui_status: 'LINKED',
        disclosure_acknowledged: true,
        group_jid: 'g@g.us',
        group_name: 'Announce',
        phone_number: '316',
      },
    });
    render(<WhatsAppIntegrationCard organizationId="org-1" />);
    expect(await screen.findByText('unlink')).toBeInTheDocument();
    fireEvent.click(screen.getByText('unlink'));
    expect(messagingApi.unlinkWhatsAppIntegration).not.toHaveBeenCalled();
    fireEvent.click(screen.getByText('confirmUnlink'));
    expect(messagingApi.unlinkWhatsAppIntegration).toHaveBeenCalled();
  });
});