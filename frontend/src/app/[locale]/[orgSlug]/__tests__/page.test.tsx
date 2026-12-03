import { render, screen, waitFor } from '@testing-library/react';
import OrgLandingPage from '../page';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
  useLocale: () => 'en',
}));

jest.mock('@/i18n/routing', () => ({
  Link: ({ children, href }: { children: React.ReactNode; href: string }) => (
    <a href={href}>{children}</a>
  ),
}));

jest.mock('@/contexts/OrgContext', () => ({
  useOrg: () => ({ id: 'org-1', slug: 'test-org', name: 'Test Org' }),
}));

jest.mock('@/contexts/AuthContext', () => ({
  useAuth: () => ({
    isAuthenticated: false,
    isLoading: false,
    user: null,
    orgMemberships: [],
  }),
}));

jest.mock('@/lib/api/endpoints/nights', () => ({
  nightsApi: {
    listOpenOccurrences: jest.fn().mockResolvedValue({ data: [] }),
  },
}));

jest.mock('@/lib/api/endpoints/organizations', () => ({
  organizationsApi: {
    joinBySlug: jest.fn(),
  },
}));

describe('OrgLandingPage', () => {
  it('renders welcome copy', async () => {
    render(<OrgLandingPage />);
    await waitFor(() => expect(screen.getByText('welcome')).toBeInTheDocument());
  });

  it('shows register and login for guests without upcoming nights card', async () => {
    render(<OrgLandingPage />);
    await waitFor(() => expect(screen.getByText('register')).toBeInTheDocument());
    expect(screen.getByText('login')).toBeInTheDocument();
    expect(screen.queryByText('upcomingNights')).not.toBeInTheDocument();
  });
});