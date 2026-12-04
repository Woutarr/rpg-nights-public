import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import { TwoFactorSection } from '../TwoFactorSection';

jest.mock('qrcode.react', () => ({
  QRCodeSVG: ({ value }: { value: string }) => <div data-testid="qr">{value}</div>,
}));

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string, values?: { count?: number }) => {
    if (key === 'twoFactorBackupCodesRemaining' && values?.count !== undefined) {
      return `backup-${values.count}`;
    }
    return key;
  },
}));

jest.mock('@/lib/api', () => ({
  userApi: {
    getMfaStatus: jest.fn(),
    startMfaSetup: jest.fn(),
    confirmMfaSetup: jest.fn(),
    disableMfa: jest.fn(),
    regenerateMfaBackupCodes: jest.fn(),
  },
}));

const { userApi } = jest.requireMock('@/lib/api') as {
  userApi: {
    getMfaStatus: jest.Mock;
    startMfaSetup: jest.Mock;
    confirmMfaSetup: jest.Mock;
    disableMfa: jest.Mock;
    regenerateMfaBackupCodes: jest.Mock;
  };
};

describe('TwoFactorSection', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    userApi.getMfaStatus.mockResolvedValue({
      data: { enabled: false, unused_backup_codes: 0, can_disable: true },
    });
  });

  it('shows setup flow when 2FA is off', async () => {
    render(<TwoFactorSection />);
    await waitFor(() => {
      expect(screen.getByText('twoFactorStartSetup')).toBeInTheDocument();
    });
    fireEvent.change(screen.getByLabelText('currentPassword'), {
      target: { value: 'secret123' },
    });
    userApi.startMfaSetup.mockResolvedValue({
      data: { manual_secret: 'ABCD', provisioning_uri: 'otpauth://test' },
    });
    fireEvent.click(screen.getByText('twoFactorStartSetup'));
    await waitFor(() => {
      expect(userApi.startMfaSetup).toHaveBeenCalledWith('secret123');
      expect(screen.getByTestId('qr')).toBeInTheDocument();
    });
  });

  it('shows enrolled actions and hides disable when not allowed', async () => {
    userApi.getMfaStatus.mockResolvedValue({
      data: { enabled: true, unused_backup_codes: 8, can_disable: false },
    });
    render(<TwoFactorSection />);
    await waitFor(() => {
      expect(screen.getByText('backup-8')).toBeInTheDocument();
      expect(screen.getByText('twoFactorRequiredNotice')).toBeInTheDocument();
    });
    expect(screen.queryByText('twoFactorDisable')).not.toBeInTheDocument();
    expect(screen.getByText('twoFactorRegenerateBackupCodes')).toBeInTheDocument();
  });
});