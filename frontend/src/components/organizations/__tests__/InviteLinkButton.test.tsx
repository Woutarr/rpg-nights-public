import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { InviteLinkButton } from '../InviteLinkButton';

const mockShowSuccess = jest.fn();
const mockShowError = jest.fn();

jest.mock('@/contexts/ToastContext', () => ({
  useToast: () => ({
    showSuccess: mockShowSuccess,
    showError: mockShowError,
  }),
}));

jest.mock('next-intl', () => ({
  useLocale: () => 'en',
  useTranslations: () => (key: string) => key,
}));

describe('InviteLinkButton', () => {
  beforeEach(() => {
    mockShowSuccess.mockReset();
    mockShowError.mockReset();
    Object.assign(navigator, {
      clipboard: { writeText: jest.fn().mockResolvedValue(undefined) },
    });
  });

  it('copies invite link on click', async () => {
    render(<InviteLinkButton slug="test-org" />);
    fireEvent.click(screen.getByRole('button', { name: 'copyInviteLink' }));
    await waitFor(() => {
      expect(navigator.clipboard.writeText).toHaveBeenCalled();
      expect(mockShowSuccess).toHaveBeenCalledWith('inviteCopied');
    });
  });
});