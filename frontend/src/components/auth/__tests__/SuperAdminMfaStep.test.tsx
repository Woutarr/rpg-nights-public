import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { SuperAdminMfaStep } from '../SuperAdminMfaStep';

jest.mock('qrcode.react', () => ({
  QRCodeSVG: ({ value, 'aria-label': ariaLabel }: { value: string; 'aria-label'?: string }) => (
    <svg data-testid="mfa-qr" aria-label={ariaLabel} data-value={value} />
  ),
}));

jest.mock('@/lib/api', () => ({
  authApi: {
    mfaSetupStart: jest.fn(),
    mfaSetupConfirm: jest.fn(),
    mfaVerify: jest.fn(),
  },
  setAccessToken: jest.fn(),
}));

const { authApi } = jest.requireMock('@/lib/api');

describe('SuperAdminMfaStep', () => {
  it('offers setup when not enrolled', () => {
    render(
      <SuperAdminMfaStep
        mfaToken="token"
        totpEnrolled={false}
        onSuccess={jest.fn()}
        onCancel={jest.fn()}
      />
    );
    expect(screen.getByText('startSetup')).toBeInTheDocument();
  });

  it('shows QR code from provisioning URI after setup start', async () => {
    const uri = 'otpauth://totp/Issuer:user@example.com?secret=ABCDEF&issuer=Issuer';
    authApi.mfaSetupStart.mockResolvedValue({
      data: { provisioning_uri: uri, manual_secret: 'ABCDEF' },
    });
    render(
      <SuperAdminMfaStep
        mfaToken="token"
        totpEnrolled={false}
        onSuccess={jest.fn()}
        onCancel={jest.fn()}
      />
    );
    fireEvent.click(screen.getByRole('button', { name: 'startSetup' }));
    await waitFor(() => {
      expect(screen.getByTestId('mfa-qr')).toHaveAttribute('data-value', uri);
    });
    expect(screen.getByText('ABCDEF')).toBeInTheDocument();
    expect(screen.queryByText(uri)).not.toBeInTheDocument();
  });

  it('asks for a code when already enrolled', () => {
    render(
      <SuperAdminMfaStep
        mfaToken="token"
        totpEnrolled
        onSuccess={jest.fn()}
        onCancel={jest.fn()}
      />
    );
    expect(screen.getByLabelText('codeLabel')).toBeInTheDocument();
  });

  it('calls verify API on submit when enrolled', async () => {
    authApi.mfaVerify.mockResolvedValue({
      data: { access_token: 'jwt', token_type: 'bearer' },
    });
    const onSuccess = jest.fn();
    render(
      <SuperAdminMfaStep
        mfaToken="token"
        totpEnrolled
        onSuccess={onSuccess}
        onCancel={jest.fn()}
      />
    );
    fireEvent.change(screen.getByLabelText('codeLabel'), {
      target: { value: '123456' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'verify' }));
    await Promise.resolve();
    expect(authApi.mfaVerify).toHaveBeenCalledWith('token', '123456');
  });
});