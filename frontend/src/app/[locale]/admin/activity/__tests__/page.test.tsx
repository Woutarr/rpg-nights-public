import { render, screen } from '@testing-library/react';
import AdminActivityPage from '../page';

jest.mock('@/hooks/useAdminOrgScope', () => ({
  useAdminOrgScope: () => ({
    isSuperAdmin: true,
    lockedOrgId: '',
    isAllOrganizations: true,
  }),
}));

jest.mock('@/i18n/routing', () => ({
  useRouter: () => ({ replace: jest.fn() }),
}));

jest.mock('@/lib/api/endpoints/audit', () => ({
  auditApi: {
    listForOrganization: jest.fn(),
  },
}));

describe('AdminActivityPage', () => {
  it('shows select-org hint when no organisation is selected', () => {
    render(<AdminActivityPage />);
    expect(screen.getByText('selectOrgHint')).toBeInTheDocument();
  });
});