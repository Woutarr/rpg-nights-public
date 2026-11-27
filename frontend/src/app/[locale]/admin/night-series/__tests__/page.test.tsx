import { render, screen } from '@testing-library/react';
import AdminNightSeriesPage from '../page';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
}));

jest.mock('@/hooks/useAdminOrgScope', () => ({
  useAdminOrgScope: () => ({
    lockedOrgId: '',
    showOrgPicker: true,
    isSuperAdmin: true,
    activeOrganizationId: null,
    isAllOrganizations: true,
  }),
}));

jest.mock('@/contexts/ToastContext', () => ({
  useToast: () => ({ showError: jest.fn() }),
}));

jest.mock('@/lib/api', () => ({
  nightsApi: {
    listSeries: jest.fn().mockResolvedValue({ data: [] }),
    listOrganizations: jest.fn().mockResolvedValue({
      data: [{ id: 'org-1', name: 'Club', slug: 'club' }],
    }),
    createSeries: jest.fn(),
  },
}));

jest.mock('@/lib/api/endpoints/organizations', () => ({
  organizationsApi: { listAdmin: jest.fn().mockResolvedValue({ data: [] }) },
}));

jest.mock('@/contexts/ActiveOrgContext', () => ({
  ALL_ORGS_SLUG: '',
  useActiveOrg: () => ({
    selectableOrgs: [{ id: 'org-1', name: 'Club', slug: 'club' }],
    setActiveOrgBySlug: jest.fn(),
    switcherValue: '',
  }),
}));

describe('AdminNightSeriesPage', () => {
  it('shows org scope empty state when no org is selected', async () => {
    render(<AdminNightSeriesPage />);
    expect(await screen.findByText('selectOrgDescription')).toBeInTheDocument();
  });
});