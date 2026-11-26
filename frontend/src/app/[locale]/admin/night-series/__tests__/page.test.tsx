import { render, screen } from '@testing-library/react';
import AdminNightSeriesPage from '../page';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
}));

jest.mock('@/contexts/AuthContext', () => ({
  useAuth: () => ({ primaryOrgAdminId: null }),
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

describe('AdminNightSeriesPage', () => {
  it('keeps organization selector visible', async () => {
    render(<AdminNightSeriesPage />);
    expect(await screen.findByText('organization')).toBeInTheDocument();
  });
});