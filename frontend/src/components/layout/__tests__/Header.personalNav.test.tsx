import { fireEvent, render, screen } from '@testing-library/react';
import { Header } from '../Header';

const mockPush = jest.fn();
let mockPathname = '/my/history';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
}));

jest.mock('@/i18n/routing', () => ({
  Link: ({
    children,
    href,
    className,
    style,
  }: {
    children: React.ReactNode;
    href: string;
    className?: string;
    style?: React.CSSProperties;
  }) => (
    <a href={href} className={className} style={style}>
      {children}
    </a>
  ),
  useRouter: () => ({ push: mockPush }),
  usePathname: () => mockPathname,
}));

jest.mock('@/lib/api/endpoints/gmCredits', () => ({
  gmCreditsApi: {
    myNavVisible: jest.fn().mockResolvedValue({ data: { visible: true } }),
  },
}));

jest.mock('@/contexts/AuthContext', () => ({
  useAuth: jest.fn(),
}));

jest.mock('@/contexts/ActiveOrgContext', () => ({
  useActiveOrg: () => ({
    activeOrg: { id: '1', name: 'Club', slug: 'club', icon_url: null },
    activeOrganizationId: '1',
    canAccessAdmin: true,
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

import { useAuth } from '@/contexts/AuthContext';

const mockedUseAuth = useAuth as jest.Mock;

describe('Header personal nav', () => {
  beforeEach(() => {
    mockPush.mockClear();
    mockPathname = '/my/history';
  });

  it('hides player and club-night nav for SUPER_ADMIN', () => {
    mockedUseAuth.mockReturnValue({
      user: { global_role: 'SUPER_ADMIN', email: 'super@example.com' },
      isAuthenticated: true,
      logout: jest.fn(),
    });
    render(<Header />);
    expect(screen.queryByText('clubNights')).not.toBeInTheDocument();
    expect(screen.queryByText('myHistory')).not.toBeInTheDocument();
    expect(screen.queryByText('myCredits')).not.toBeInTheDocument();
    expect(screen.getByText('Admin')).toBeInTheDocument();
  });

  it('hides club-night nav for guests', () => {
    mockedUseAuth.mockReturnValue({
      user: null,
      isAuthenticated: false,
      logout: jest.fn(),
    });
    render(<Header />);
    expect(screen.queryByText('clubNights')).not.toBeInTheDocument();
  });

  it('shows My history for a normal user', () => {
    mockedUseAuth.mockReturnValue({
      user: { global_role: 'USER', email: 'user@example.com' },
      isAuthenticated: true,
      logout: jest.fn(),
    });
    render(<Header />);
    expect(screen.getByText('myHistory')).toBeInTheDocument();
  });

  it('does not emphasize Admin off /admin', () => {
    mockedUseAuth.mockReturnValue({
      user: { global_role: 'USER', email: 'user@example.com' },
      isAuthenticated: true,
      logout: jest.fn(),
    });
    mockPathname = '/my/history';
    render(<Header />);
    const admin = screen.getByRole('link', { name: 'Admin' });
    expect(admin.className).not.toMatch(/font-medium/);
    expect(admin).toHaveStyle({ color: 'var(--color-text-secondary)' });
    const history = screen.getByRole('link', { name: 'myHistory' });
    expect(history.className).toMatch(/font-medium/);
    expect(history).toHaveStyle({ color: 'var(--color-primary)' });
  });

  it('emphasizes Admin on /admin', () => {
    mockedUseAuth.mockReturnValue({
      user: { global_role: 'SUPER_ADMIN', email: 'super@example.com' },
      isAuthenticated: true,
      logout: jest.fn(),
    });
    mockPathname = '/admin';
    render(<Header />);
    const admin = screen.getByRole('link', { name: 'Admin' });
    expect(admin.className).toMatch(/font-medium/);
    expect(admin).toHaveStyle({ color: 'var(--color-primary)' });
  });

  it('keeps settings and logout inside the account menu until it is opened', () => {
    mockedUseAuth.mockReturnValue({
      user: { global_role: 'USER', email: 'user@example.com', full_name: 'Player One' },
      isAuthenticated: true,
      logout: jest.fn(),
    });
    render(<Header />);
    expect(screen.queryByRole('button', { name: 'logout' })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'accountMenu' }));
    expect(screen.getByRole('link', { name: 'settings' })).toHaveAttribute('href', '/my/settings');
    expect(screen.getByRole('button', { name: 'logout' })).toBeInTheDocument();
  });

  it('redirects to login on logout', () => {
    const logout = jest.fn();
    mockedUseAuth.mockReturnValue({
      user: { global_role: 'USER', email: 'user@example.com' },
      isAuthenticated: true,
      logout,
    });
    render(<Header />);
    fireEvent.click(screen.getByRole('button', { name: 'accountMenu' }));
    fireEvent.click(screen.getByRole('button', { name: 'logout' }));
    expect(logout).toHaveBeenCalled();
    expect(mockPush).toHaveBeenCalledWith('/auth/login');
  });
});