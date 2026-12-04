import { render, waitFor } from '@testing-library/react';
import OrgSlugHomeRedirect from '../page';

const mockReplace = jest.fn();

jest.mock('@/i18n/routing', () => ({
  useRouter: () => ({ replace: mockReplace }),
}));

jest.mock('@/contexts/OrgContext', () => ({
  useOrg: () => ({ id: 'org-1', slug: 'test-org', name: 'Test Org' }),
}));

const mockAuth = jest.fn();
jest.mock('@/contexts/AuthContext', () => ({
  useAuth: () => mockAuth(),
}));

describe('OrgSlugHomeRedirect', () => {
  beforeEach(() => {
    mockReplace.mockClear();
  });

  it('redirects guests to home', async () => {
    mockAuth.mockReturnValue({
      isAuthenticated: false,
      isLoading: false,
      user: null,
    });
    render(<OrgSlugHomeRedirect />);
    await waitFor(() => expect(mockReplace).toHaveBeenCalledWith('/'));
  });

  it('redirects signed-in members to org nights', async () => {
    mockAuth.mockReturnValue({
      isAuthenticated: true,
      isLoading: false,
      user: { global_role: 'USER' },
    });
    render(<OrgSlugHomeRedirect />);
    await waitFor(() =>
      expect(mockReplace).toHaveBeenCalledWith('/test-org/nights')
    );
  });

  it('redirects super admins to admin', async () => {
    mockAuth.mockReturnValue({
      isAuthenticated: true,
      isLoading: false,
      user: { global_role: 'SUPER_ADMIN' },
    });
    render(<OrgSlugHomeRedirect />);
    await waitFor(() => expect(mockReplace).toHaveBeenCalledWith('/admin'));
  });
});