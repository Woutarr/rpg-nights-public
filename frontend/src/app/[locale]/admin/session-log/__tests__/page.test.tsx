import { render, screen } from '@testing-library/react';
import AdminSessionLogPage from '../page';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string, vars?: Record<string, unknown>) => {
    if (vars && 'total' in vars) return `${vars.from}-${vars.to}`;
    return key;
  },
}));

jest.mock('@/hooks/useAdminOrgScope', () => ({
  useAdminOrgScope: () => ({ lockedOrgId: null, isAllOrganizations: true }),
}));

jest.mock('@/lib/api/endpoints/nights', () => ({
  nightsApi: {
    listAdminSessionEvents: jest.fn(),
    getAdminSessionEventSummary: jest.fn(),
    downloadAdminSessionEventsCsv: jest.fn(),
  },
}));

describe('AdminSessionLogPage', () => {
  it('shows org hint when no organisation is selected', () => {
    render(<AdminSessionLogPage />);
    expect(screen.getByText('selectOrgHint')).toBeInTheDocument();
  });
});