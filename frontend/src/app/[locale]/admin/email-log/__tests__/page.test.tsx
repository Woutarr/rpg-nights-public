import { render, screen, waitFor } from '@testing-library/react';
import AdminEmailLogPage from '../page';

const mockReplace = jest.fn();

jest.mock('next-intl', () => ({
  useTranslations: (ns: string) => (key: string) => `${ns}.${key}`,
}));

jest.mock('@/i18n/routing', () => ({
  useRouter: () => ({ replace: mockReplace }),
}));

jest.mock('@/hooks/useAdminOrgScope', () => ({
  useAdminOrgScope: jest.fn(),
}));

jest.mock('@/lib/api/endpoints/emailLog', () => ({
  emailLogApi: {
    list: jest.fn().mockResolvedValue({
      data: {
        items: [
          {
            id: '1',
            to_email: 'a@b.com',
            to_name: null,
            subject: 'Test',
            status: 'accepted',
            backend: 'smtp',
            error_message: null,
            created_at: '2026-01-01T12:00:00Z',
          },
        ],
        total: 1,
      },
    }),
    download: jest.fn(),
  },
}));

import { useAdminOrgScope } from '@/hooks/useAdminOrgScope';

const mockedScope = useAdminOrgScope as jest.Mock;

describe('AdminEmailLogPage', () => {
  beforeEach(() => {
    mockReplace.mockClear();
  });

  it('redirects non-super-admins', () => {
    mockedScope.mockReturnValue({ isSuperAdmin: false });
    render(<AdminEmailLogPage />);
    expect(mockReplace).toHaveBeenCalledWith('/admin');
  });

  it('renders log rows for super admin', async () => {
    mockedScope.mockReturnValue({ isSuperAdmin: true });
    render(<AdminEmailLogPage />);
    await waitFor(() => {
      expect(screen.getAllByText('Test').length).toBeGreaterThan(0);
    });
    expect(screen.getAllByText('a@b.com').length).toBeGreaterThan(0);
  });
});