import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import AdminNightSeriesPage from '../page';
import { nightsApi } from '@/lib/api';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
}));

jest.mock('@/hooks/useAdminOrgScope', () => ({
  useAdminOrgScope: () => ({
    lockedOrgId: 'org-1',
    showOrgPicker: false,
    isSuperAdmin: true,
    activeOrganizationId: 'org-1',
    isAllOrganizations: false,
  }),
}));

jest.mock('@/contexts/ToastContext', () => ({
  useToast: () => ({ showError: jest.fn(), showSuccess: jest.fn() }),
}));

jest.mock('@/lib/api', () => ({
  nightsApi: {
    listSeries: jest.fn().mockResolvedValue({
      data: [
        {
          id: 'series-1',
          organization_id: 'org-1',
          name: 'Wed',
          frequency: 'WEEKLY',
          waitlist_enabled: true,
          visible_occurrence_count: 1,
          player_payments_enabled: true,
          local_start_time: '19:00:00',
          local_end_time: '23:00:00',
        },
      ],
    }),
    listOrganizations: jest.fn().mockResolvedValue({
      data: [{ id: 'org-1', name: 'Club', slug: 'club' }],
    }),
    listSeriesScheduleConflicts: jest.fn().mockResolvedValue({ data: { conflicts: [] } }),
    listSeriesOccurrences: jest.fn().mockResolvedValue({
      data: [
        {
          id: 'occ-1',
          series_id: 'series-1',
          organization_id: 'org-1',
          organization_timezone: 'Europe/Amsterdam',
          starts_at: '2026-12-09T18:00:00.000Z',
          ends_at: '2026-12-09T22:00:00.000Z',
          status: 'SCHEDULED',
          bookable: true,
        },
        {
          id: 'occ-2',
          series_id: 'series-1',
          organization_id: 'org-1',
          organization_timezone: 'Europe/Amsterdam',
          starts_at: '2026-12-16T18:00:00.000Z',
          ends_at: '2026-12-16T22:00:00.000Z',
          status: 'SCHEDULED',
          bookable: false,
        },
      ],
    }),
    listVenues: jest.fn().mockResolvedValue({
      data: [{ id: 'venue-1', name: 'Main hall', organization_id: 'org-1' }],
    }),
    listRooms: jest.fn().mockResolvedValue({
      data: [{ id: 'room-1', venue_id: 'venue-1', name: 'Basement' }],
    }),
    listRoomTables: jest.fn().mockResolvedValue({
      data: [{ id: 'table-1', room_id: 'room-1', label: 'T1' }],
    }),
    listResourceBlocks: jest.fn().mockResolvedValue({ data: [] }),
    createSeries: jest.fn(),
    updateSeries: jest.fn(),
    previewSeriesDeletion: jest.fn().mockResolvedValue({
      data: { permanent: false, upcoming_table_count: 2, upcoming_booking_count: 3 },
    }),
    deleteSeries: jest.fn().mockResolvedValue({}),
  },
}));

jest.mock('@/contexts/ActiveOrgContext', () => ({
  ALL_ORGS_SLUG: '',
  useActiveOrg: () => ({
    selectableOrgs: [{ id: 'org-1', name: 'Club', slug: 'club' }],
    setActiveOrgBySlug: jest.fn(),
    switcherValue: '',
  }),
}));

describe('AdminNightSeriesPage', () => {
  it('shows open and not-yet-open labels on managed dates', async () => {
    render(<AdminNightSeriesPage />);
    fireEvent.click(await screen.findByText('manageDates'));
    expect(await screen.findByText('dateOpen')).toBeInTheDocument();
    expect(screen.getByText('dateNotOpenYet')).toBeInTheDocument();
  });

  it('lists venues with close actions on a scheduled date', async () => {
    render(<AdminNightSeriesPage />);
    fireEvent.click(await screen.findByText('manageDates'));
    expect((await screen.findAllByText('Main hall')).length).toBeGreaterThan(0);
    expect((await screen.findAllByText('closeVenue')).length).toBeGreaterThan(0);
    expect(screen.getAllByLabelText('dateVisibilityLabel').length).toBeGreaterThan(0);
  });

  it('shows nested room after expanding venue', async () => {
    render(<AdminNightSeriesPage />);
    fireEvent.click(await screen.findByText('manageDates'));
    const expand = await screen.findAllByLabelText('expandNested');
    fireEvent.click(expand[0]);
    expect(await screen.findByText('Basement')).toBeInTheDocument();
    expect(screen.getAllByText('closeVenue').length).toBeGreaterThan(1);
  });

  it('updates player payments when series checkbox is toggled', async () => {
    const updateSeries = nightsApi.updateSeries as jest.Mock;
    updateSeries.mockResolvedValue({
      data: { id: 'series-1', player_payments_enabled: false },
    });
    render(<AdminNightSeriesPage />);
    fireEvent.click(await screen.findByText('editSeries'));
    const checkbox = screen.getByLabelText('playerPaymentsEnabled');
    fireEvent.click(checkbox);
    await waitFor(() =>
      expect(updateSeries).toHaveBeenCalledWith('series-1', {
        player_payments_enabled: false,
      })
    );
  });

  it('deletes a series only after confirmation', async () => {
    const deleteSeries = nightsApi.deleteSeries as jest.Mock;
    render(<AdminNightSeriesPage />);
    fireEvent.click(await screen.findByText('deleteSeries'));
    expect(await screen.findByText('deleteSeriesConfirmUsed')).toBeInTheDocument();
    expect(deleteSeries).not.toHaveBeenCalled();
    fireEvent.click(screen.getByText('delete'));
    await waitFor(() => expect(deleteSeries).toHaveBeenCalledWith('series-1'));
  });

  it('defaults the start date of a new series to today', async () => {
    render(<AdminNightSeriesPage />);
    fireEvent.click(await screen.findByText('createSeries'));
    const today = new Date();
    const pad = (n: number) => String(n).padStart(2, '0');
    expect(screen.getByLabelText('startDate')).toHaveValue(
      `${pad(today.getDate())}/${pad(today.getMonth() + 1)}/${today.getFullYear()}`
    );
  });

  it('closes the series settings after saving or on close', async () => {
    (nightsApi.updateSeries as jest.Mock).mockResolvedValue({ data: { id: 'series-1' } });
    render(<AdminNightSeriesPage />);
    expect(await screen.findByText('editSeries')).toBeInTheDocument();
    expect(screen.queryByText('seriesLocationsLabel')).not.toBeInTheDocument();

    fireEvent.click(screen.getByText('editSeries'));
    fireEvent.click(screen.getByText('editSeriesSchedule'));
    fireEvent.click(screen.getByText('saveSeriesSchedule'));
    await waitFor(() =>
      expect(screen.queryByText('seriesLocationsLabel')).not.toBeInTheDocument()
    );

    fireEvent.click(screen.getByText('editSeries'));
    fireEvent.click(screen.getByText('save'));
    await waitFor(() =>
      expect(screen.queryByText('seriesLocationsLabel')).not.toBeInTheDocument()
    );

    fireEvent.click(screen.getByText('editSeries'));
    fireEvent.click(screen.getByText('closeSeriesEditor'));
    expect(screen.queryByText('seriesLocationsLabel')).not.toBeInTheDocument();
  });
});
