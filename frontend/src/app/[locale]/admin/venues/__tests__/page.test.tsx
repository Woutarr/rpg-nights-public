import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import AdminVenuesPage from '../page';

const mockCreateVenue = jest.fn();
const mockListVenues = jest.fn();
const mockListOrganizations = jest.fn();

jest.mock('next-intl', () => ({
  useTranslations: (ns: string) => (key: string) => (ns === 'Common' ? key : key),
}));

jest.mock('@/hooks/useAdminOrgScope', () => ({
  useAdminOrgScope: () => ({
    lockedOrgId: 'org-1',
    showOrgPicker: false,
    isSuperAdmin: false,
    activeOrganizationId: 'org-1',
    isAllOrganizations: false,
  }),
}));

jest.mock('@/contexts/ToastContext', () => ({
  useToast: () => ({ showError: jest.fn() }),
}));

jest.mock('@/lib/api', () => ({
  nightsApi: {
    listOrganizations: (...args: unknown[]) => mockListOrganizations(...args),
    listVenues: (...args: unknown[]) => mockListVenues(...args),
    listRooms: jest.fn().mockResolvedValue({ data: [] }),
    listRoomTables: jest.fn().mockResolvedValue({ data: [] }),
    createVenue: (...args: unknown[]) => mockCreateVenue(...args),
    createRoom: jest.fn(),
    createRoomTable: jest.fn(),
  },
}));

describe('AdminVenuesPage', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockListOrganizations.mockResolvedValue({
      data: [{ id: 'org-1', name: 'Club', slug: 'club' }],
    });
    mockListVenues.mockResolvedValue({ data: [] });
    mockCreateVenue.mockResolvedValue({
      data: { id: 'v-new', organization_id: 'org-1', name: 'Hall' },
    });
  });

  it('opens add venue modal and submits', async () => {
    render(<AdminVenuesPage />);

    await waitFor(() => {
      expect(mockListOrganizations).toHaveBeenCalled();
    });

    fireEvent.click(screen.getByText('addVenue'));
    expect(screen.getByRole('dialog')).toBeInTheDocument();

    const inputs = screen.getAllByRole('textbox');
    fireEvent.change(inputs[0], { target: { value: 'New Hall' } });
    fireEvent.click(screen.getByText('save'));

    await waitFor(() => {
      expect(mockCreateVenue).toHaveBeenCalledWith({
        organization_id: 'org-1',
        name: 'New Hall',
        address: undefined,
      });
    });
  });
});