import { render, screen, waitFor } from '@testing-library/react';
import { PublicOrgRows } from '../PublicOrgRows';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string, vars?: Record<string, string>) =>
    vars?.org ? `${key}:${vars.org}` : key,
  useLocale: () => 'en',
}));

const mockHomePreview = jest.fn();

jest.mock('@/lib/api/endpoints/organizations', () => ({
  organizationsApi: {
    homePreview: (...args: unknown[]) => mockHomePreview(...args),
  },
}));

const mockAuth = jest.fn();
jest.mock('@/contexts/AuthContext', () => ({
  useAuth: () => mockAuth(),
}));

const mockActiveOrg = jest.fn();
jest.mock('@/contexts/ActiveOrgContext', () => ({
  ALL_ORGS_SLUG: '',
  useActiveOrg: () => mockActiveOrg(),
}));

const publicRows = [
  {
    id: 'org-a',
    name: 'Alpha RPG',
    slug: 'alpha-rpg',
    timezone: 'Europe/Amsterdam',
    icon_url: null,
    tables: [
      {
        id: 't1',
        title: 'Preview game',
        confirmed_count: 0,
        max_players: 4,
        occurrence_starts_at: '2030-01-01T18:00:00Z',
        occurrence_ends_at: '2030-01-01T22:00:00Z',
      },
    ],
  },
];

describe('PublicOrgRows', () => {
  beforeEach(() => {
    mockHomePreview.mockResolvedValue({ data: publicRows });
    mockAuth.mockReturnValue({ isAuthenticated: false });
    mockActiveOrg.mockReturnValue({
      activeOrganizationId: null,
      isAllOrganizations: false,
    });
  });

  it('shows signup button per public org when anonymous', async () => {
    render(<PublicOrgRows />);
    expect(await screen.findByRole('button', { name: 'signUpForOrg:Alpha RPG' })).toBeInTheDocument();
    expect(mockHomePreview).toHaveBeenCalledWith(undefined);
    const orgLink = screen.getByRole('link', { name: 'Alpha RPG' });
    expect(orgLink).toHaveAttribute('href', '/alpha-rpg/auth/register');
  });

  it('loads only active org when authenticated member', async () => {
    mockAuth.mockReturnValue({ isAuthenticated: true });
    mockActiveOrg.mockReturnValue({
      activeOrganizationId: 'org-a',
      isAllOrganizations: false,
    });
    render(<PublicOrgRows />);
    await waitFor(() => {
      expect(mockHomePreview).toHaveBeenCalledWith('org-a');
    });
    expect(screen.queryByRole('button', { name: /signUpForOrg/ })).not.toBeInTheDocument();
    expect(await screen.findByText('Preview game')).toBeInTheDocument();
    const orgLink = screen.getByRole('link', { name: 'Alpha RPG' });
    expect(orgLink).toHaveAttribute('href', '/alpha-rpg/nights');
  });
});