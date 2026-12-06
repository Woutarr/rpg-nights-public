import { render, screen } from '@testing-library/react';
import { Header } from '../Header';

let mockPathname = '/admin/sessions';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
}));

jest.mock('@/i18n/routing', () => ({
  Link: ({ children, href }: { children: React.ReactNode; href: string }) => (
    <a href={href}>{children}</a>
  ),
  useRouter: () => ({ push: jest.fn() }),
  usePathname: () => mockPathname,
}));

jest.mock('@/lib/api/endpoints/gmCredits', () => ({
  gmCreditsApi: {
    myNavVisible: jest.fn().mockResolvedValue({ data: { visible: false } }),
  },
}));

jest.mock('@/contexts/AuthContext', () => ({
  useAuth: () => ({
    user: { global_role: 'SUPER_ADMIN', email: 'super@example.com' },
    isAuthenticated: true,
    logout: jest.fn(),
  }),
}));

jest.mock('@/contexts/ActiveOrgContext', () => ({
  useActiveOrg: () => ({
    activeOrg: { id: '1', name: 'Club', slug: 'club', icon_url: null },
    activeOrganizationId: '1',
    canAccessAdmin: true,
    canCollectPayments: false,
    displayOrgLabel: null,
    scopedPath: (p: string) => p,
    showOrgSwitcher: true,
  }),
}));

jest.mock('@/hooks/useOrgFromPath', () => ({
  useOrgFromPath: () => ({ org: null, isResolving: false }),
}));

jest.mock('../OrgSwitcher', () => ({
  OrgSwitcher: () => <div data-testid="header-org-switcher" />,
}));

jest.mock('../ThemeToggle', () => ({
  ThemeToggle: () => null,
}));

jest.mock('../LanguageSwitcher', () => ({
  LanguageSwitcher: () => null,
}));

describe('Header admin routes', () => {
  it('does not render the header org switcher on /admin paths', () => {
    mockPathname = '/admin/members';
    render(<Header />);
    expect(screen.queryByTestId('header-org-switcher')).not.toBeInTheDocument();
  });

  it('renders the header org switcher outside admin', () => {
    mockPathname = '/my/history';
    render(<Header />);
    expect(screen.getByTestId('header-org-switcher')).toBeInTheDocument();
  });
});