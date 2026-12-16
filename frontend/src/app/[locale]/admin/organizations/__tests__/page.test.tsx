import { render, screen, fireEvent, waitFor, within } from '@testing-library/react';
import AdminOrganizationsPage from '../page';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
  useLocale: () => 'en',
}));

jest.mock('@/i18n/routing', () => ({
  Link: ({ children }: { children: React.ReactNode }) => <a>{children}</a>,
  useRouter: () => ({ push: jest.fn() }),
}));

const mockRefreshUser = jest.fn().mockResolvedValue(null);
jest.mock('@/contexts/AuthContext', () => ({
  useAuth: () => ({ user: mockUser, refreshUser: mockRefreshUser }),
}));
const mockUser = { global_role: 'SUPER_ADMIN' };

const mockRefreshOrganizations = jest.fn().mockResolvedValue(undefined);
jest.mock('@/contexts/ActiveOrgContext', () => {
  const setActiveOrgBySlug = jest.fn();
  return {
    useActiveOrg: () => ({
      setActiveOrgBySlug,
      refreshOrganizations: mockRefreshOrganizations,
    }),
  };
});

const showSuccess = jest.fn();
const showError = jest.fn();
jest.mock('@/contexts/ToastContext', () => {
  return { useToast: () => ({ showSuccess: mockShowSuccess, showError: mockShowError }) };
});
const mockShowSuccess = (message: string) => showSuccess(message);
const mockShowError = (message: string) => showError(message);

jest.mock('@/components/organizations/InviteLinkButton', () => ({
  InviteLinkButton: () => <button type="button">invite</button>,
}));

const mockListAdmin = jest.fn();
const mockArchive = jest.fn();
const mockRestore = jest.fn();
const mockPurge = jest.fn();
jest.mock('@/lib/api/endpoints/organizations', () => ({
  organizationsApi: {
    listAdmin: (...args: unknown[]) => mockListAdmin(...args),
    archive: (...args: unknown[]) => mockArchive(...args),
    restore: (...args: unknown[]) => mockRestore(...args),
    purge: (...args: unknown[]) => mockPurge(...args),
    create: jest.fn(),
  },
}));

const DAY = 24 * 60 * 60 * 1000;
const activeOrg = {
  id: 'org-1',
  name: 'Leiden RPG',
  slug: 'leiden-rpg',
  timezone: 'Europe/Amsterdam',
  archived_at: null,
  purge_available_at: null,
};
const archivedOrg = (unlocksInDays: number) => ({
  ...activeOrg,
  archived_at: new Date(Date.now() - DAY).toISOString(),
  purge_available_at: new Date(Date.now() + unlocksInDays * DAY).toISOString(),
});

describe('AdminOrganizationsPage archiving', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockListAdmin.mockResolvedValue({ data: [activeOrg] });
    mockArchive.mockResolvedValue({ data: {} });
    mockRestore.mockResolvedValue({ data: {} });
    mockPurge.mockResolvedValue({});
  });

  it('asks for archived organisations only when the toggle is on', async () => {
    render(<AdminOrganizationsPage />);
    await screen.findAllByText('Leiden RPG');
    expect(mockListAdmin).toHaveBeenLastCalledWith(false);

    fireEvent.click(screen.getByLabelText('showArchived'));

    await waitFor(() => expect(mockListAdmin).toHaveBeenLastCalledWith(true));
  });

  it('archives only after confirmation and refreshes the org switcher', async () => {
    render(<AdminOrganizationsPage />);
    // DataGrid renders each row twice (table and mobile cards).
    fireEvent.click((await screen.findAllByRole('button', { name: 'archive' }))[0]);
    expect(mockArchive).not.toHaveBeenCalled();

    const dialog = screen.getByRole('dialog');
    expect(within(dialog).getByText('archiveWarning')).toBeInTheDocument();
    fireEvent.click(within(dialog).getByRole('button', { name: 'archive' }));

    await waitFor(() => expect(mockArchive).toHaveBeenCalledWith('org-1'));
    await waitFor(() => expect(mockRefreshOrganizations).toHaveBeenCalled());
    expect(mockRefreshUser).toHaveBeenCalled();
  });

  it('offers restore but not invites or deletion while retention runs', async () => {
    mockListAdmin.mockResolvedValue({ data: [archivedOrg(30)] });
    render(<AdminOrganizationsPage />);

    const deleteButtons = await screen.findAllByRole('button', { name: 'deletePermanently' });
    deleteButtons.forEach((button) => expect(button).toBeDisabled());
    expect(screen.queryByRole('button', { name: 'invite' })).not.toBeInTheDocument();
    fireEvent.click(screen.getAllByRole('button', { name: 'restore' })[0]);

    await waitFor(() => expect(mockRestore).toHaveBeenCalledWith('org-1'));
  });

  it('deletes permanently only once the slug is typed', async () => {
    mockListAdmin.mockResolvedValue({ data: [archivedOrg(-1)] });
    render(<AdminOrganizationsPage />);
    fireEvent.click((await screen.findAllByRole('button', { name: 'deletePermanently' }))[0]);

    const dialog = screen.getByRole('dialog');
    const confirm = within(dialog).getByRole('button', { name: 'deletePermanently' });
    expect(confirm).toBeDisabled();
    fireEvent.change(within(dialog).getByRole('textbox'), {
      target: { value: 'leiden-rpg' },
    });
    fireEvent.click(confirm);

    await waitFor(() => expect(mockPurge).toHaveBeenCalledWith('org-1', 'leiden-rpg'));
  });
});
