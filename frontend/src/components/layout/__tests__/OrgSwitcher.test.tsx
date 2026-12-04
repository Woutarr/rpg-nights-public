import { render, screen, fireEvent } from '@testing-library/react';
import { OrgSwitcher } from '../OrgSwitcher';

const mockSetActiveOrgBySlug = jest.fn();

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
}));

jest.mock('@/contexts/AuthContext', () => ({
  useAuth: () => ({ user: { global_role: 'USER' } }),
}));

jest.mock('@/contexts/ActiveOrgContext', () => ({
  ALL_ORGS_SLUG: '',
  useActiveOrg: jest.fn(),
}));

import { useActiveOrg } from '@/contexts/ActiveOrgContext';

const mockedUseActiveOrg = useActiveOrg as jest.Mock;

describe('OrgSwitcher', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('renders nothing for a single organisation', () => {
    mockedUseActiveOrg.mockReturnValue({
      showOrgSwitcher: false,
      selectableOrgs: [],
      switcherValue: 'alpha',
      setActiveOrgBySlug: mockSetActiveOrgBySlug,
    });
    const { container } = render(<OrgSwitcher />);
    expect(container.firstChild).toBeNull();
  });

  it('can appear after the first render without changing hook order', () => {
    mockedUseActiveOrg.mockReturnValue({
      showOrgSwitcher: false,
      selectableOrgs: [],
      switcherValue: 'alpha',
      setActiveOrgBySlug: mockSetActiveOrgBySlug,
    });
    const { rerender } = render(<OrgSwitcher />);
    expect(screen.queryByRole('combobox')).not.toBeInTheDocument();

    mockedUseActiveOrg.mockReturnValue({
      showOrgSwitcher: true,
      selectableOrgs: [
        { id: '1', name: 'Alpha', slug: 'alpha' },
        { id: '2', name: 'Beta', slug: 'beta' },
      ],
      switcherValue: 'alpha',
      setActiveOrgBySlug: mockSetActiveOrgBySlug,
    });
    rerender(<OrgSwitcher />);
    expect(screen.getByRole('combobox')).toBeInTheDocument();
  });

  it('lists organisations and handles change', () => {
    mockedUseActiveOrg.mockReturnValue({
      showOrgSwitcher: true,
      selectableOrgs: [
        { id: '1', name: 'Alpha', slug: 'alpha' },
        { id: '2', name: 'Beta', slug: 'beta' },
      ],
      switcherValue: 'alpha',
      setActiveOrgBySlug: mockSetActiveOrgBySlug,
    });
    render(<OrgSwitcher />);
    const select = screen.getByRole('combobox');
    expect(select).toBeInTheDocument();
    fireEvent.change(select, { target: { value: 'beta' } });
    expect(mockSetActiveOrgBySlug).toHaveBeenCalledWith('beta');
  });
});