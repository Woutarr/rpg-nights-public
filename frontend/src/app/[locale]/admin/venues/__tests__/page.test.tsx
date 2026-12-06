import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import AdminVenuesPage from '../page';

const mockCreateVenue = jest.fn();
const mockUpdateVenue = jest.fn();
const mockDeleteVenue = jest.fn();
const mockListVenues = jest.fn();
const mockListRooms = jest.fn();
const mockListRoomTables = jest.fn();
const mockListOrganizations = jest.fn();

jest.mock('next-intl', () => ({
  useTranslations: (ns: string) => (key: string, vars?: Record<string, string>) => {
    if (vars) {
      return Object.entries(vars).reduce(
        (s, [k, v]) => s.replace(`{${k}}`, v),
        key
      );
    }
    return ns === 'Common' ? key : key;
  },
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
    listRooms: (...args: unknown[]) => mockListRooms(...args),
    listRoomTables: (...args: unknown[]) => mockListRoomTables(...args),
    createVenue: (...args: unknown[]) => mockCreateVenue(...args),
    updateVenue: (...args: unknown[]) => mockUpdateVenue(...args),
    deleteVenue: (...args: unknown[]) => mockDeleteVenue(...args),
    createRoom: jest.fn(),
    updateRoom: jest.fn(),
    deleteRoom: jest.fn(),
    createRoomTable: jest.fn(),
    updateRoomTable: jest.fn(),
    deleteRoomTable: jest.fn(),
  },
}));

describe('AdminVenuesPage', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockListOrganizations.mockResolvedValue({
      data: [{ id: 'org-1', name: 'Club', slug: 'club' }],
    });
    mockListVenues.mockResolvedValue({
      data: [
        {
          id: 'v-1',
          organization_id: 'org-1',
          name: 'Hall',
          address: 'Main 1',
        },
      ],
    });
    mockListRooms.mockResolvedValue({
      data: [{ id: 'r-1', venue_id: 'v-1', name: 'Basement' }],
    });
    mockListRoomTables.mockResolvedValue({
      data: [{ id: 't-1', room_id: 'r-1', label: 'T1', max_players: 6 }],
    });
    mockCreateVenue.mockResolvedValue({
      data: { id: 'v-new', organization_id: 'org-1', name: 'New Hall' },
    });
    mockUpdateVenue.mockResolvedValue({
      data: { id: 'v-1', organization_id: 'org-1', name: 'Updated Hall' },
    });
    mockDeleteVenue.mockResolvedValue({});
  });

  it('opens add venue modal and submits', async () => {
    mockListVenues.mockResolvedValueOnce({ data: [] }).mockResolvedValue({ data: [] });
    render(<AdminVenuesPage />);

    await waitFor(() => {
      expect(mockListOrganizations).toHaveBeenCalled();
    });

    fireEvent.click(screen.getAllByText('addVenue')[0]);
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

  it('shows venue tree and edits venue', async () => {
    render(<AdminVenuesPage />);

    await waitFor(() => {
      expect(screen.getByText('Hall')).toBeInTheDocument();
      expect(screen.getByText('Basement')).toBeInTheDocument();
      expect(screen.getByText(/T1/)).toBeInTheDocument();
    });

    const editButtons = screen.getAllByText('edit');
    fireEvent.click(editButtons[0]);

    const nameInput = screen.getAllByRole('textbox')[0];
    fireEvent.change(nameInput, { target: { value: 'Updated Hall' } });
    fireEvent.click(screen.getByText('save'));

    await waitFor(() => {
      expect(mockUpdateVenue).toHaveBeenCalledWith('v-1', {
        name: 'Updated Hall',
        address: 'Main 1',
      });
    });
  });

  it('confirms venue delete', async () => {
    render(<AdminVenuesPage />);

    await waitFor(() => {
      expect(screen.getByText('Hall')).toBeInTheDocument();
    });

    const removeButtons = screen.getAllByText('remove');
    fireEvent.click(removeButtons[0]);
    expect(screen.getByText('confirmRemoveVenueTitle')).toBeInTheDocument();

    const confirmButtons = screen.getAllByText('remove');
    fireEvent.click(confirmButtons[confirmButtons.length - 1]);

    await waitFor(() => {
      expect(mockDeleteVenue).toHaveBeenCalledWith('v-1');
    });
  });
});