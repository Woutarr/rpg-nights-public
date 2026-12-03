import { render, screen, waitFor } from '@testing-library/react';
import { VenuePicker } from '../VenuePicker';
import { nightsApi } from '@/lib/api';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string, values?: Record<string, string>) => {
    if (key === 'autoSelected' && values?.path) return `Auto: ${values.path}`;
    return key;
  },
}));

jest.mock('@/lib/api', () => ({
  nightsApi: {
    listVenues: jest.fn(),
    listRooms: jest.fn(),
    listRoomTables: jest.fn(),
    takenTablesForOccurrence: jest.fn(),
    blockedResourcesForOccurrence: jest.fn(),
  },
}));

const emptyBlocked = {
  data: { venue_ids: [] as string[], room_ids: [] as string[], room_table_ids: [] as string[] },
};

describe('VenuePicker', () => {
  const onSelect = jest.fn();

  beforeEach(() => {
    jest.clearAllMocks();
    (nightsApi.takenTablesForOccurrence as jest.Mock).mockResolvedValue({
      data: { room_table_ids: [] },
    });
    (nightsApi.blockedResourcesForOccurrence as jest.Mock).mockResolvedValue(emptyBlocked);
    (nightsApi.listVenues as jest.Mock).mockResolvedValue({
      data: [{ id: 'v1', organization_id: 'org1', name: 'Hall', address: '' }],
    });
    (nightsApi.listRooms as jest.Mock).mockResolvedValue({
      data: [{ id: 'r1', venue_id: 'v1', name: 'Basement' }],
    });
    (nightsApi.listRoomTables as jest.Mock).mockResolvedValue({
      data: [{ id: 't1', room_id: 'r1', label: 'T1' }],
    });
  });

  it('auto-selects a single child at each level', async () => {
    render(
      <VenuePicker organizationId="org1" occurrenceId="occ-1" onSelect={onSelect} />
    );

    await waitFor(() => {
      expect(onSelect).toHaveBeenCalledWith('t1', 'Hall → Basement → T1');
    });

    expect(screen.getByText(/Auto: Hall → Basement → T1/)).toBeInTheDocument();
  });

  it('does not auto-select a taken table', async () => {
    (nightsApi.takenTablesForOccurrence as jest.Mock).mockResolvedValue({
      data: { room_table_ids: ['t1'] },
    });

    render(
      <VenuePicker organizationId="org1" occurrenceId="occ-1" onSelect={onSelect} />
    );

    await waitFor(() => {
      expect(nightsApi.listRoomTables).toHaveBeenCalled();
    });

    expect(onSelect).not.toHaveBeenCalledWith('t1', expect.any(String));
  });

  it('does not auto-select a closed venue', async () => {
    (nightsApi.blockedResourcesForOccurrence as jest.Mock).mockResolvedValue({
      data: {
        venue_ids: ['v1'],
        room_ids: ['r1'],
        room_table_ids: ['t1'],
      },
    });

    render(
      <VenuePicker organizationId="org1" occurrenceId="occ-1" onSelect={onSelect} />
    );

    await waitFor(() => {
      expect(nightsApi.blockedResourcesForOccurrence).toHaveBeenCalled();
    });

    expect(onSelect).not.toHaveBeenCalled();
  });

  it('does not auto-select a closed table', async () => {
    (nightsApi.blockedResourcesForOccurrence as jest.Mock).mockResolvedValue({
      data: {
        venue_ids: [],
        room_ids: [],
        room_table_ids: ['t1'],
      },
    });

    render(
      <VenuePicker organizationId="org1" occurrenceId="occ-1" onSelect={onSelect} />
    );

    await waitFor(() => {
      expect(nightsApi.listRoomTables).toHaveBeenCalled();
    });

    expect(onSelect).not.toHaveBeenCalledWith('t1', expect.any(String));
  });

  it('marks a closed table option disabled', async () => {
    (nightsApi.blockedResourcesForOccurrence as jest.Mock).mockResolvedValue({
      data: {
        venue_ids: [],
        room_ids: [],
        room_table_ids: ['t1'],
      },
    });

    render(
      <VenuePicker organizationId="org1" occurrenceId="occ-1" onSelect={onSelect} />
    );

    await waitFor(() => {
      expect(nightsApi.listRoomTables).toHaveBeenCalled();
    });

    const tableSelect = screen.getAllByRole('combobox')[2];
    const option = Array.from(tableSelect.querySelectorAll('option')).find(
    (el) => el.getAttribute('value') === 't1'
  );
    expect(option).toBeDefined();
    expect(option).toBeDisabled();
  });
});