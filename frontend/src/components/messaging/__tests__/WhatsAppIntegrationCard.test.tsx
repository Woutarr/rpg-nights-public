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

describe('WhatsAppIntegrationCard', () => {
  beforeEach(() => {
    (messagingApi.getWhatsAppIntegration as jest.Mock).mockResolvedValue({
      data: {
        enabled: false,
        status: 'NOT_CONNECTED',
        ui_status: 'NOT_CONFIGURED',
        disclosure_acknowledged: false,
      },
    });
    (messagingApi.acknowledgeWhatsAppDisclosure as jest.Mock).mockResolvedValue({
      data: { disclosure_acknowledged: true, ui_status: 'NOT_CONFIGURED' },
    });
  });

  it('gates linking behind disclosure', async () => {
    render(<WhatsAppIntegrationCard organizationId="org-1" />);
    expect(await screen.findByText('disclosureText')).toBeInTheDocument();
    const checkbox = await screen.findByRole('checkbox');
    fireEvent.click(checkbox);
    fireEvent.click(screen.getByText('acknowledge'));
    expect(messagingApi.acknowledgeWhatsAppDisclosure).toHaveBeenCalled();
  });
});