import { render, screen } from '@testing-library/react';
import AdminMembersPage from '../page';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
  useLocale: () => 'en',
}));

const mockUseAdminOrgScope = jest.fn();
jest.mock('@/hooks/useAdminOrgScope', () => ({
  useAdminOrgScope: () => mockUseAdminOrgScope(),
}));

const mockUseActiveOrg = jest.fn();
jest.mock('@/contexts/ActiveOrgContext', () => ({
  useActiveOrg: () => mockUseActiveOrg(),
}));

const mockListMembers = jest.fn().mockResolvedValue({ data: [] });
const mockUpdateMember = jest.fn().mockResolvedValue({ data: {} });

jest.mock('@/lib/api/endpoints/organizations', () => ({
  organizationsApi: {
    listMembers: (...args: unknown[]) => mockListMembers(...args),
    addMember: jest.fn(),
    updateMember: (...args: unknown[]) => mockUpdateMember(...args),
    updateMemberRole: jest.fn(),
    removeMember: jest.fn(),
  },
}));

jest.mock('@/contexts/ToastContext', () => ({
  useToast: () => ({
    showSuccess: jest.fn(),
    showError: jest.fn(),
  }),
}));

describe('AdminMembersPage', () => {
  beforeEach(() => {
    mockUseAdminOrgScope.mockReset();
    mockUseActiveOrg.mockReset();
    Object.assign(navigator, {
      clipboard: { writeText: jest.fn().mockResolvedValue(undefined) },
    });
  });

  it('shows copy invite link when an organisation is selected', async () => {
    mockUseAdminOrgScope.mockReturnValue({
      lockedOrgId: 'org-uuid-1',
      showOrgPicker: false,
    });
    mockUseActiveOrg.mockReturnValue({
      activeOrg: { id: 'org-uuid-1', slug: 'leiden-rpg-nights', name: 'Leiden' },
      selectableOrgs: [],
      setActiveOrgBySlug: jest.fn(),
      switcherValue: 'leiden-rpg-nights',
    });

    render(<AdminMembersPage />);

    expect(await screen.findByRole('button', { name: 'copyInviteLink' })).toBeInTheDocument();
  });

  it('hides copy invite link when no organisation is in scope', () => {
    mockUseAdminOrgScope.mockReturnValue({
      lockedOrgId: '',
      showOrgPicker: true,
    });
    mockUseActiveOrg.mockReturnValue({
      activeOrg: null,
      selectableOrgs: [{ id: '1', slug: 'org-a', name: 'Org A' }],
      setActiveOrgBySlug: jest.fn(),
      switcherValue: '',
    });

    render(<AdminMembersPage />);

    expect(screen.queryByRole('button', { name: 'copyInviteLink' })).not.toBeInTheDocument();
  });

  it('shows payment collector checkbox checked and disabled for org admins', async () => {
    mockUseAdminOrgScope.mockReturnValue({
      lockedOrgId: 'org-uuid-1',
      showOrgPicker: false,
    });
    mockUseActiveOrg.mockReturnValue({
      activeOrg: { id: 'org-uuid-1', slug: 'leiden-rpg-nights', name: 'Leiden' },
    });
    mockListMembers.mockResolvedValue({
      data: [
        {
          membership_id: 'm1',
          user_id: 'u1',
          organization_id: 'org-uuid-1',
          email: 'admin@example.com',
          role: 'ADMIN',
          can_collect_payments: false,
        },
      ],
    });

    render(<AdminMembersPage />);

    const box = await screen.findByRole('checkbox');
    expect(box).toBeChecked();
    expect(box).toBeDisabled();
  });
});