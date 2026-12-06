import { render, screen } from '@testing-library/react';
import { Header } from '../Header';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
}));

jest.mock('@/i18n/routing', () => ({
  Link: ({ children, href }: { children: React.ReactNode; href: string }) => (
    <a href={href}>{children}</a>
  ),
  useRouter: () => ({ push: jest.fn() }),
  usePathname: () => '/admin/members',
}));

jest.mock('@/contexts/AuthContext', () => ({
  useAuth: () => ({
    user: { global_role: 'USER', full_name: 'Leiden Org Admin' },
    isAuthenticated: true,
    logout: jest.fn(),
  }),
}));

jest.mock('@/contexts/ActiveOrgContext', () => ({
  useActiveOrg: () => ({
    activeOrg: {
      id: '1',
      name: 'Leiden RPG Nights',
      slug: 'leiden-rpg-nights',
      icon_url: null,
    },
    activeOrganizationId: '1',
    canAccessAdmin: true,
    canCollectPayments: false,
    displayOrgLabel: null,
    scopedPath: (p: string) => `/leiden-rpg-nights${p}`,
    showOrgSwitcher: false,
  }),
}));

jest.mock('@/hooks/useOrgFromPath', () => ({
  useOrgFromPath: () => ({ org: null, isResolving: false }),
}));

jest.mock('../OrgSwitcher', () => ({
  OrgSwitcher: () => null,
}));

jest.mock('../LanguageSwitcher', () => ({
  LanguageSwitcher: () => null,
}));

jest.mock('../ThemeToggle', () => ({
  ThemeToggle: () => null,
}));

jest.mock('@/lib/api/endpoints/gmCredits', () => ({
  gmCreditsApi: { myNavVisible: jest.fn().mockResolvedValue({ data: { visible: false } }) },
}));

describe('Header home link', () => {
  it('points org admins at game nights', () => {
    render(<Header />);
    const link = screen.getByText('Leiden RPG Nights').closest('a');
    expect(link).toHaveAttribute('href', '/leiden-rpg-nights/nights');
  });
});