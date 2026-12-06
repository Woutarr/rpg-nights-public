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
  usePathname: () => '/my/history',
}));

jest.mock('@/contexts/AuthContext', () => ({
  useAuth: () => ({
    user: null,
    isAuthenticated: false,
    logout: jest.fn(),
  }),
}));

jest.mock('@/contexts/ActiveOrgContext', () => ({
  useActiveOrg: () => ({
    activeOrg: {
      id: '1',
      name: 'Leiden RPG Nights',
      slug: 'leiden-rpg-nights',
      icon_url: '/api/v1/media/abc/content',
    },
    canAccessAdmin: false,
    displayOrgLabel: null,
    scopedPath: (p: string) => p,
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

describe('Header branding', () => {
  it('shows org icon and name when active org has icon_url', () => {
    render(<Header />);
    const link = screen.getByText('Leiden RPG Nights').closest('a');
    expect(link).toHaveAttribute('href', '/');
    expect(link?.querySelector('img')).toBeTruthy();
    expect(screen.getByText('Leiden RPG Nights')).toBeInTheDocument();
    expect(screen.queryByText('Structura Ludis')).not.toBeInTheDocument();
  });
});