import { render, waitFor } from '@testing-library/react';
import AdminHistoryRedirectPage from '../page';

const replace = jest.fn();

jest.mock('@/i18n/routing', () => ({
  useRouter: () => ({ replace }),
}));

describe('AdminHistoryRedirectPage', () => {
  it('redirects to admin sessions', async () => {
    render(<AdminHistoryRedirectPage />);
    await waitFor(() => {
      expect(replace).toHaveBeenCalledWith('/admin/sessions');
    });
  });
});