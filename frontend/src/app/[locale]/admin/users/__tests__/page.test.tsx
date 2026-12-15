import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import AdminUsersPage from '../page';

jest.mock('next-intl', () => ({
  useTranslations: (ns: string) => (key: string) => `${ns}.${key}`,
  useLocale: () => 'en',
}));

jest.mock('next/navigation', () => ({
  useSearchParams: () => new URLSearchParams(),
}));

const mockPush = jest.fn();
jest.mock('@/i18n/routing', () => ({
  useRouter: () => ({ push: mockPush }),
}));

const mockListUsers = jest.fn();
const mockSendPasswordReset = jest.fn().mockResolvedValue({});
const mockResendInvite = jest.fn();

jest.mock('@/lib/api', () => ({
  adminApi: {
    listUsers: (...args: unknown[]) => mockListUsers(...args),
    resendInvite: (...args: unknown[]) => mockResendInvite(...args),
    sendPasswordReset: (...args: unknown[]) => mockSendPasswordReset(...args),
    downloadUsersCsv: jest.fn(),
    updateUserRole: jest.fn(),
    updateUserStatus: jest.fn(),
    getUserOrganizationMemberships: jest.fn(),
    setUserOrganizationMemberships: jest.fn(),
  },
}));

jest.mock('@/lib/api/endpoints/organizations', () => ({
  organizationsApi: {
    listAdmin: jest.fn().mockResolvedValue({ data: [] }),
  },
}));

jest.mock('@/contexts/ToastContext', () => ({
  useToast: () => ({
    showSuccess: jest.fn(),
    showError: jest.fn(),
  }),
}));

jest.mock('@/contexts/AuthContext', () => ({
  useAuth: () => ({
    user: {
      id: 'admin-id',
      global_role: 'SUPER_ADMIN',
    },
  }),
}));

jest.mock('@/components/admin/AddUserModal', () => ({
  AddUserModal: () => null,
}));

jest.mock('@/components/admin/UserOrganizationMembershipEditor', () => ({
  UserOrganizationMembershipEditor: () => null,
}));

describe('AdminUsersPage', () => {
  beforeEach(() => {
    mockListUsers.mockReset();
    mockSendPasswordReset.mockReset();
    mockSendPasswordReset.mockResolvedValue({});
    mockPush.mockReset();
  });

  it('shows send password reset for active users who are not pending invite', async () => {
    mockListUsers.mockResolvedValue({
      data: {
        total: 1,
        items: [
          {
            id: 'user-1',
            email: 'active@example.com',
            full_name: 'Active User',
            global_role: 'USER',
            is_active: true,
            email_verified: true,
            invited_at: null,
            last_login: '2026-01-01T00:00:00Z',
            organizations: [],
          },
        ],
      },
    });

    render(<AdminUsersPage />);

    await waitFor(() => {
      expect(
        screen.getAllByRole('button', {
          name: 'SuperAdmin.userManagement.sendPasswordReset',
        }).length
      ).toBeGreaterThan(0);
    });
  });

  it('hides send password reset for pending invites', async () => {
    mockListUsers.mockResolvedValue({
      data: {
        total: 1,
        items: [
          {
            id: 'user-2',
            email: 'pending@example.com',
            full_name: 'Pending',
            global_role: 'USER',
            is_active: true,
            email_verified: false,
            invited_at: '2026-01-01T00:00:00Z',
            last_login: null,
            organizations: [],
          },
        ],
      },
    });

    render(<AdminUsersPage />);

    await waitFor(() => {
      expect(
        screen.getAllByRole('button', { name: 'SuperAdmin.userManagement.resendInvite' })
          .length
      ).toBeGreaterThan(0);
    });

    expect(
      screen.queryAllByRole('button', {
        name: 'SuperAdmin.userManagement.sendPasswordReset',
      })
    ).toHaveLength(0);
  });

  it('calls sendPasswordReset after confirm', async () => {
    mockListUsers.mockResolvedValue({
      data: {
        total: 1,
        items: [
          {
            id: 'user-3',
            email: 'reset@example.com',
            full_name: 'Reset Me',
            global_role: 'USER',
            is_active: true,
            email_verified: true,
            invited_at: null,
            last_login: '2026-01-01T00:00:00Z',
            organizations: [],
          },
        ],
      },
    });

    render(<AdminUsersPage />);

    const rowButtons = await screen.findAllByRole('button', {
      name: 'SuperAdmin.userManagement.sendPasswordReset',
    });
    fireEvent.click(rowButtons[0]);

    const confirmButtons = await screen.findAllByRole('button', {
      name: 'SuperAdmin.userManagement.sendPasswordReset',
    });
    fireEvent.click(confirmButtons[confirmButtons.length - 1]);

    await waitFor(() => {
      expect(mockSendPasswordReset).toHaveBeenCalledWith('user-3');
    });
  });
});