import { fireEvent, render, screen } from '@testing-library/react';
import { WhatsAppIntegrationCard } from '../WhatsAppIntegrationCard';
import { messagingApi } from '@/lib/api/endpoints/messaging';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
}));

const mockUseAuth = jest.fn(() => ({
  user: { global_role: 'USER' },
  orgMemberships: [{ organization_id: 'org-1', role: 'ADMIN' }],
}));

jest.mock('@/contexts/AuthContext', () => ({
  useAuth: () => mockUseAuth(),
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
    mockUseAuth.mockReturnValue({
      user: { global_role: 'USER' },
      orgMemberships: [{ organization_id: 'org-1', role: 'ADMIN' }],
    });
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

  it('shows phone access notice for super admin without org admin', async () => {
    mockUseAuth.mockReturnValue({
      user: { global_role: 'SUPER_ADMIN' },
      orgMemberships: [],
    });
    (messagingApi.getWhatsAppIntegration as jest.Mock).mockResolvedValue({
      data: {
        enabled: false,
        status: 'NOT_CONNECTED',
        ui_status: 'NOT_CONFIGURED',
        disclosure_acknowledged: true,
      },
    });
    render(<WhatsAppIntegrationCard organizationId="org-1" />);
    expect(await screen.findByText('phoneAccessRequired')).toBeInTheDocument();
  });

  it('starts QR link when QR tab is clicked', async () => {
    (messagingApi.getWhatsAppIntegration as jest.Mock).mockResolvedValue({
      data: {
        enabled: false,
        status: 'NOT_CONNECTED',
        ui_status: 'NOT_CONFIGURED',
        disclosure_acknowledged: true,
      },
    });
    (messagingApi.startWhatsAppLink as jest.Mock).mockResolvedValue({
      data: { state: 'linking', qr: 'data:image/png;base64,abc' },
    });
    render(<WhatsAppIntegrationCard organizationId="org-1" />);
    const qrTab = await screen.findByText('tabQr');
    fireEvent.click(qrTab);
    expect(messagingApi.startWhatsAppLink).toHaveBeenCalledWith('org-1', { method: 'qr' });
  });

  it('renders link status error from sidecar', async () => {
    (messagingApi.getWhatsAppIntegration as jest.Mock).mockResolvedValue({
      data: {
        enabled: false,
        status: 'NOT_CONNECTED',
        ui_status: 'NOT_CONFIGURED',
        disclosure_acknowledged: true,
      },
    });
    (messagingApi.startWhatsAppLink as jest.Mock).mockResolvedValue({
      data: { state: 'linking', error: 'pairing failed' },
    });
    render(<WhatsAppIntegrationCard organizationId="org-1" />);
    fireEvent.click(await screen.findByText('tabQr'));
    expect(await screen.findByText('pairing failed')).toBeInTheDocument();
  });

  it('submits pairing with phone on form submit', async () => {
    (messagingApi.getWhatsAppIntegration as jest.Mock).mockResolvedValue({
      data: {
        enabled: false,
        status: 'NOT_CONNECTED',
        ui_status: 'NOT_CONFIGURED',
        disclosure_acknowledged: true,
      },
    });
    (messagingApi.startWhatsAppLink as jest.Mock).mockResolvedValue({
      data: { state: 'linking', pairing_code: 'ABCD-EFGH' },
    });
    render(<WhatsAppIntegrationCard organizationId="org-1" />);
    fireEvent.click(await screen.findByText('tabPairing'));
    fireEvent.change(screen.getByPlaceholderText('phonePlaceholder'), {
      target: { value: '31612345678' },
    });
    fireEvent.click(screen.getByText('startLink'));
    expect(messagingApi.startWhatsAppLink).toHaveBeenCalledWith('org-1', {
      method: 'pairing',
      phone: '31612345678',
    });
  });

  it('marks non-admin groups in the dropdown', async () => {
    (messagingApi.getWhatsAppIntegration as jest.Mock).mockResolvedValue({
      data: {
        enabled: false,
        status: 'CONNECTED',
        ui_status: 'LINKED',
        disclosure_acknowledged: true,
        phone_number: '+31000000000',
        group_jid: null,
      },
    });
    (messagingApi.listWhatsAppGroups as jest.Mock).mockResolvedValue({
      data: {
        auto_selected: null,
        candidates: [
          {
            jid: 'g1@g.us',
            name: 'Announce',
            selfIsAdmin: false,
          },
        ],
      },
    });
    render(<WhatsAppIntegrationCard organizationId="org-1" />);
    expect(await screen.findByText('chooseGroup')).toBeInTheDocument();
    expect(await screen.findByText(/Announce.*notAdminSuffix/)).toBeInTheDocument();
  });
});