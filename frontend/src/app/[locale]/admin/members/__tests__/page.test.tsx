import { render, screen, waitFor, fireEvent, within } from '@testing-library/react';
import AdminMembersPage from '../page';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string, values?: Record<string, string>) =>
    values ? `${key}:${Object.values(values).join(',')}` : key,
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
const mockSendMemberPasswordReset = jest.fn().mockResolvedValue({});
const mockAddMember = jest.fn();
const mockShowSuccess = jest.fn();

jest.mock('@/lib/api/endpoints/organizations', () => ({
  organizationsApi: {
    listMembers: (...args: unknown[]) => mockListMembers(...args),
    addMember: (...args: unknown[]) => mockAddMember(...args),
    updateMember: (...args: unknown[]) => mockUpdateMember(...args),
    updateMemberRole: jest.fn(),
    removeMember: jest.fn(),
    sendMemberPasswordReset: (...args: unknown[]) => mockSendMemberPasswordReset(...args),
  },
}));

jest.mock('@/contexts/ToastContext', () => ({
  useToast: () => ({
    showSuccess: mockShowSuccess,
    showError: jest.fn(),
  }),
}));

describe('AdminMembersPage', () => {
  beforeEach(() => {
    mockUseAdminOrgScope.mockReset();
    mockUseActiveOrg.mockReset();
    mockListMembers.mockReset();
    mockListMembers.mockResolvedValue({ data: [] });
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

  it('shows add member fields only after opening the modal', async () => {
    mockUseAdminOrgScope.mockReturnValue({
      lockedOrgId: 'org-uuid-1',
      showOrgPicker: false,
    });
    mockUseActiveOrg.mockReturnValue({
      activeOrg: { id: 'org-uuid-1', slug: 'leiden-rpg-nights', name: 'Leiden' },
    });

    render(<AdminMembersPage />);

    await screen.findByRole('button', { name: 'addMember' });
    expect(screen.queryByLabelText('email')).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'addMember' }));

    const dialog = screen.getByRole('dialog');
    expect(within(dialog).getByLabelText('email')).toBeInTheDocument();
    expect(within(dialog).getByLabelText('role')).toBeInTheDocument();
  });

  it('offers org admin as a role when adding a member', async () => {
    mockUseAdminOrgScope.mockReturnValue({
      lockedOrgId: 'org-uuid-1',
      showOrgPicker: false,
    });
    mockUseActiveOrg.mockReturnValue({
      activeOrg: { id: 'org-uuid-1', slug: 'leiden-rpg-nights', name: 'Leiden' },
    });

    render(<AdminMembersPage />);

    fireEvent.click(await screen.findByRole('button', { name: 'addMember' }));

    const dialog = screen.getByRole('dialog');
    const roleSelect = within(dialog).getByLabelText('role');
    expect(within(roleSelect).getByRole('option', { name: 'roleAdmin' })).toHaveAttribute(
      'value',
      'ADMIN'
    );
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

    await screen.findByRole('button', { name: 'downloadCsv' });
    await waitFor(() => {
      expect(mockListMembers).toHaveBeenCalledWith('org-uuid-1');
    });
    await waitFor(() => {
      expect(screen.queryByText('empty')).not.toBeInTheDocument();
    });
    expect(screen.getAllByText('admin@example.com').length).toBeGreaterThan(0);

    const box = screen.getAllByLabelText('canCollectPayments')[0];
    expect(box).toBeChecked();
    expect(box).toBeDisabled();
  });

  it('calls sendMemberPasswordReset after confirm', async () => {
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
          membership_id: 'm2',
          user_id: 'u2',
          organization_id: 'org-uuid-1',
          email: 'member@example.com',
          role: 'MEMBER',
          can_collect_payments: false,
        },
      ],
    });

    render(<AdminMembersPage />);

    const rowButtons = await screen.findAllByRole('button', { name: 'sendPasswordReset' });
    fireEvent.click(rowButtons[0]);

    const confirmButtons = await screen.findAllByRole('button', { name: 'sendPasswordReset' });
    fireEvent.click(confirmButtons[confirmButtons.length - 1]);

    await waitFor(() => {
      expect(mockSendMemberPasswordReset).toHaveBeenCalledWith('org-uuid-1', 'u2');
    });
  });

  describe('adding by email', () => {
    const scopeOrg = () => {
      mockUseAdminOrgScope.mockReturnValue({ lockedOrgId: 'org-uuid-1', showOrgPicker: false });
      mockUseActiveOrg.mockReturnValue({
        activeOrg: { id: 'org-uuid-1', slug: 'leiden-rpg-nights', name: 'Leiden' },
      });
    };

    const submit = async (value: string) => {
      render(<AdminMembersPage />);
      fireEvent.click(await screen.findByRole('button', { name: 'addMember' }));
      const dialog = screen.getByRole('dialog');
      fireEvent.change(within(dialog).getByLabelText('email'), { target: { value } });
      fireEvent.click(within(dialog).getByRole('button', { name: 'add' }));
    };

    beforeEach(() => {
      mockAddMember.mockReset();
      mockShowSuccess.mockReset();
      scopeOrg();
    });

    it('explains that people without an account get an invitation', async () => {
      render(<AdminMembersPage />);
      fireEvent.click(await screen.findByRole('button', { name: 'addMember' }));
      expect(within(screen.getByRole('dialog')).getByText('addMemberHint')).toBeInTheDocument();
    });

    it('reports an invitation when the backend invited the person', async () => {
      mockAddMember.mockResolvedValue({
        data: { email: 'new@example.org', invited: true, invite_pending: true },
      });
      await submit('new@example.org');
      await waitFor(() =>
        expect(mockShowSuccess).toHaveBeenCalledWith('inviteSent:new@example.org')
      );
      expect(mockAddMember).toHaveBeenCalledWith('org-uuid-1', {
        email: 'new@example.org',
        role: 'GM',
      });
    });

    it('reports a direct add for an existing account', async () => {
      mockAddMember.mockResolvedValue({ data: { email: 'old@example.org', invited: false } });
      await submit('old@example.org');
      await waitFor(() =>
        expect(mockShowSuccess).toHaveBeenCalledWith('memberAdded:old@example.org')
      );
    });

    it('marks members whose invitation is still pending', async () => {
      mockListMembers.mockResolvedValue({
        data: [
          {
            membership_id: 'm1',
            user_id: 'u1',
            organization_id: 'org-uuid-1',
            email: 'pending@example.org',
            role: 'MEMBER',
            invite_pending: true,
          },
        ],
      });
      render(<AdminMembersPage />);
      expect((await screen.findAllByText('invitePending')).length).toBeGreaterThan(0);
    });
  });
});
