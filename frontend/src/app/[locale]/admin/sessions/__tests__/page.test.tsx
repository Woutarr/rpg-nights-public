import { render, screen } from '@testing-library/react';
import AdminSessionsPage from '../page';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
  useLocale: () => 'en',
}));

jest.mock('@/i18n/routing', () => ({
  Link: ({ children, href }: { children: React.ReactNode; href: string }) => (
    <a href={href}>{children}</a>
  ),
}));

jest.mock('@/hooks/useAdminOrgScope', () => ({
  useAdminOrgScope: () => ({
    isSuperAdmin: true,
    showOrgPicker: true,
    lockedOrgId: '',
    activeOrganizationId: null,
    isAllOrganizations: true,
  }),
}));

jest.mock('@/lib/api', () => ({
  nightsApi: {
    listAdminTables: jest.fn().mockResolvedValue({ data: { items: [], total: 0 } }),
    listAdminTableBookings: jest.fn(),
    closeAdminTable: jest.fn(),
    cancelTable: jest.fn(),
  },
  organizationsApi: { listAdmin: jest.fn().mockResolvedValue({ data: [] }) },
}));

jest.mock('@/lib/api/endpoints/organizations', () => ({
  organizationsApi: { listAdmin: jest.fn().mockResolvedValue({ data: [] }) },
}));

describe('AdminSessionsPage', () => {
  it('renders filter controls', async () => {
    render(<AdminSessionsPage />);
    expect(await screen.findByText('title')).toBeInTheDocument();
    expect(screen.getByText('applyFilters')).toBeInTheDocument();
  });
});
