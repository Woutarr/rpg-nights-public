import { render, waitFor } from '@testing-library/react';
import MyBookingsRedirectPage from '../page';

const mockReplace = jest.fn();

jest.mock('@/i18n/routing', () => ({
  useRouter: () => ({ replace: mockReplace }),
}));

describe('MyBookingsRedirectPage', () => {
  beforeEach(() => {
    mockReplace.mockClear();
  });

  it('redirects to my history', async () => {
    render(<MyBookingsRedirectPage />);
    await waitFor(() => expect(mockReplace).toHaveBeenCalledWith('/my/history'));
  });
});