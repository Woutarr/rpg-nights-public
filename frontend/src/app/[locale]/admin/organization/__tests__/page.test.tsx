import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import AdminOrganizationSettingsPage from '../page';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
}));

const mockUseAdminOrgScope = jest.fn();
jest.mock('@/hooks/useAdminOrgScope', () => ({
  useAdminOrgScope: () => mockUseAdminOrgScope(),
}));

const mockSetActiveOrgBySlug = jest.fn();
const mockRefreshUser = jest.fn().mockResolvedValue(undefined);
jest.mock('@/contexts/ActiveOrgContext', () => ({
  ALL_ORGS_SLUG: '',
  useActiveOrg: () => ({
    selectableOrgs: [{ id: 'org-1', name: 'Leiden RPG', slug: 'leiden-rpg' }],
    setActiveOrgBySlug: mockSetActiveOrgBySlug,
    switcherValue: 'leiden-rpg',
    activeOrg: null,
    showOrgSwitcher: true,
  }),
}));

jest.mock('@/contexts/AuthContext', () => ({
  useAuth: () => ({
    refreshUser: mockRefreshUser,
  }),
}));

const mockGet = jest.fn();
const mockUpdateTimezone = jest.fn();
const mockUpdateProfile = jest.fn();
const mockUpdatePublicFlag = jest.fn();

jest.mock('@/lib/api/endpoints/organizations', () => ({
  organizationsApi: {
    get: (...args: unknown[]) => mockGet(...args),
    updateTimezone: (...args: unknown[]) => mockUpdateTimezone(...args),
    updateProfile: (...args: unknown[]) => mockUpdateProfile(...args),
    updatePublicFlag: (...args: unknown[]) => mockUpdatePublicFlag(...args),
    uploadIcon: jest.fn(),
    deleteIcon: jest.fn(),
  },
}));

const showError = jest.fn();
const showSuccess = jest.fn();
jest.mock('@/contexts/ToastContext', () => ({
  useToast: () => ({
    showSuccess,
    showError,
  }),
}));

const sampleOrg = {
  id: 'org-1',
  name: 'Leiden RPG',
  slug: 'leiden-rpg',
  is_public: false,
  timezone: 'Europe/Amsterdam',
  icon_url: null,
  created_at: '2026-01-01T00:00:00Z',
};

describe('AdminOrganizationSettingsPage', () => {
  beforeEach(() => {
    mockSetActiveOrgBySlug.mockReset();
    mockRefreshUser.mockClear();
    mockUseAdminOrgScope.mockReturnValue({
      lockedOrgId: 'org-1',
      showOrgPicker: false,
    });
    mockGet.mockResolvedValue({ data: { ...sampleOrg } });
    mockUpdateTimezone.mockResolvedValue({
      data: { ...sampleOrg, timezone: 'Europe/London' },
    });
    mockUpdateProfile.mockResolvedValue({
      data: { ...sampleOrg, name: 'New Name', slug: 'new-name' },
    });
    mockUpdatePublicFlag.mockResolvedValue({
      data: { ...sampleOrg, is_public: true },
    });
  });

  it('shows editable name after load', async () => {
    render(<AdminOrganizationSettingsPage />);
    expect(await screen.findByDisplayValue('Leiden RPG')).toBeInTheDocument();
  });

  it('does not show slug field', async () => {
    render(<AdminOrganizationSettingsPage />);
    await screen.findByDisplayValue('Leiden RPG');
    expect(screen.queryByText('slug')).not.toBeInTheDocument();
  });

  it('saves profile when name changes', async () => {
    render(<AdminOrganizationSettingsPage />);
    await screen.findByDisplayValue('Leiden RPG');
    const nameInput = screen.getByDisplayValue('Leiden RPG');
    fireEvent.change(nameInput, { target: { value: 'New Name' } });
    fireEvent.click(screen.getByRole('button', { name: 'save' }));
    await waitFor(() => {
      expect(mockUpdateProfile).toHaveBeenCalledWith('org-1', { name: 'New Name' });
    });
    expect(mockSetActiveOrgBySlug).toHaveBeenCalledWith('new-name');
  });

  it('updates timezone on change', async () => {
    render(<AdminOrganizationSettingsPage />);
    await screen.findByDisplayValue('Leiden RPG');
    const select = await screen.findByRole('combobox');
    fireEvent.change(select, { target: { value: 'Europe/London' } });
    await waitFor(() => {
      expect(mockUpdateTimezone).toHaveBeenCalledWith('org-1', 'Europe/London');
    });
  });

  it('toggles public visibility', async () => {
    render(<AdminOrganizationSettingsPage />);
    await screen.findByDisplayValue('Leiden RPG');
    fireEvent.click(screen.getByRole('button', { name: 'makePublic' }));
    await waitFor(() => {
      expect(mockUpdatePublicFlag).toHaveBeenCalledWith('org-1', true);
    });
  });

  it('shows empty state when no org is selected', () => {
    mockUseAdminOrgScope.mockReturnValue({
      lockedOrgId: '',
      showOrgPicker: true,
    });
    render(<AdminOrganizationSettingsPage />);
    expect(screen.getByText('title')).toBeInTheDocument();
    expect(screen.getByText('selectOrgDescription')).toBeInTheDocument();
  });
});