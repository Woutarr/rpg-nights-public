import { render, screen } from '@testing-library/react';
import { PrivacySection } from '../PrivacySection';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
  useLocale: () => 'en',
}));

jest.mock('@/contexts/AuthContext', () => ({
  useAuth: () => ({
    user: { privacy_accepted_at: '2026-01-01T00:00:00Z' },
    refreshUser: jest.fn(),
  }),
}));

jest.mock('@/contexts/ToastContext', () => ({
  useToast: () => ({ showError: jest.fn(), showSuccess: jest.fn() }),
}));

jest.mock('@/lib/api/endpoints/user', () => ({
  userApi: {
    exportMyData: jest.fn(),
    updatePreferences: jest.fn(),
    requestAccountDeletion: jest.fn(),
  },
}));

describe('PrivacySection', () => {
  it('shows download data button', () => {
    render(<PrivacySection />);
    expect(screen.getByText('downloadData')).toBeInTheDocument();
  });

  it('shows booking email preference toggle', () => {
    render(<PrivacySection />);
    expect(screen.getByLabelText('emailNotifications')).toBeInTheDocument();
    expect(screen.getByLabelText('discussionEmailDefault')).toBeInTheDocument();
    expect(screen.queryByLabelText('marketingEmails')).not.toBeInTheDocument();
  });
});