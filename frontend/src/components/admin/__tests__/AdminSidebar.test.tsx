import { render, screen } from '@testing-library/react';
import { AdminSidebar } from '../AdminSidebar';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
}));

jest.mock('@/i18n/routing', () => ({
  Link: ({
    href,
    children,
    ...rest
  }: { href: string; children: React.ReactNode } & Record<string, unknown>) => (
    <a href={href} {...rest}>
      {children}
    </a>
  ),
  usePathname: () => '/admin/users',
}));

jest.mock('@/hooks/useAdminOrgScope', () => ({
  useAdminOrgScope: () => ({ lockedOrgId: 'org-1' }),
}));

jest.mock('@/lib/api/endpoints/gmCredits', () => ({
  gmCreditsApi: {
    pendingCount: jest.fn().mockResolvedValue({ data: { pending_requested_count: 0 } }),
  },
}));

jest.mock('@/contexts/AuthContext', () => ({
  useAuth: jest.fn(),
}));

jest.mock('@/contexts/ActiveOrgContext', () => ({
  ALL_ORGS_SLUG: '',
  useActiveOrg: jest.fn(),
}));

jest.mock('@/components/layout/OrgSwitcher', () => ({
  OrgSwitcher: () => <div data-testid="org-switcher" />,
}));

import { useAuth } from '@/contexts/AuthContext';
import { useActiveOrg } from '@/contexts/ActiveOrgContext';

const mockedUseAuth = useAuth as jest.Mock;
const mockedUseActiveOrg = useActiveOrg as jest.Mock;

describe('AdminSidebar', () => {
  beforeEach(() => {
    mockedUseActiveOrg.mockReturnValue({
      showOrgSwitcher: true,
      selectableOrgs: [{ id: '1', name: 'Alpha', slug: 'alpha' }],
      switcherValue: 'alpha',
      setActiveOrgBySlug: jest.fn(),
    });
  });

  it('shows platform group for super admin', () => {
    mockedUseAuth.mockReturnValue({ user: { global_role: 'SUPER_ADMIN' } });
    render(<AdminSidebar />);
    expect(screen.getByText('navGroupPlatform')).toBeInTheDocument();
    expect(screen.getByText('users')).toBeInTheDocument();
  });

  it('hides platform group for org admin', () => {
    mockedUseAuth.mockReturnValue({ user: { global_role: 'USER' } });
    render(<AdminSidebar />);
    expect(screen.queryByText('navGroupPlatform')).not.toBeInTheDocument();
    expect(screen.getByText('messagingChannelsNav')).toBeInTheDocument();
  });

  it('links to the messaging log for org admins', () => {
    mockedUseAuth.mockReturnValue({ user: { global_role: 'USER' } });
    render(<AdminSidebar />);
    expect(screen.getByText('messagingLogNav').closest('a')).toHaveAttribute(
      'href',
      '/admin/messaging/log'
    );
  });

  it('does not link to the public payments page', () => {
    mockedUseAuth.mockReturnValue({ user: { global_role: 'USER' } });
    render(<AdminSidebar />);
    expect(screen.getByText('paymentLogNav').closest('a')).toHaveAttribute('href', '/admin/payment-log');
    expect(screen.queryByRole('link', { name: 'paymentsNav' })).not.toBeInTheDocument();
  });

  it('groups log pages under Logs heading', () => {
    mockedUseAuth.mockReturnValue({ user: { global_role: 'SUPER_ADMIN' } });
    render(<AdminSidebar />);
    expect(screen.getByText('navGroupLogs')).toBeInTheDocument();
    expect(screen.getByText('emailLogNav').closest('a')).toHaveAttribute('href', '/admin/email-log');
  });

  it('hides super-admin-only log links for org admin', () => {
    mockedUseAuth.mockReturnValue({ user: { global_role: 'USER' } });
    render(<AdminSidebar />);
    expect(screen.getByText('navGroupLogs')).toBeInTheDocument();
    expect(screen.queryByText('emailLogNav')).not.toBeInTheDocument();
    expect(screen.queryByText('platformActivityNav')).not.toBeInTheDocument();
  });

  it('marks the current nav link with aria-current', () => {
    mockedUseAuth.mockReturnValue({ user: { global_role: 'SUPER_ADMIN' } });
    render(<AdminSidebar />);
    const usersLink = screen.getByText('users').closest('a');
    expect(usersLink).toHaveAttribute('aria-current', 'page');
  });
});