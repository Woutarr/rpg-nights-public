import { useState } from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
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

async function waitForVenueOption(venueId: string) {
  await waitFor(() => {
    const venueSelect = screen.getAllByRole('combobox')[0];
    const found = Array.from(venueSelect.querySelectorAll('option')).some(
      (el) => el.getAttribute('value') === venueId
    );
    expect(found).toBe(true);
  });
}

function wireTwoVenueLayout() {
  (nightsApi.listVenues as jest.Mock).mockResolvedValue({
    data: [
      { id: 'v1', organization_id: 'org1', name: 'Full Hall', address: '' },
      { id: 'v2', organization_id: 'org1', name: 'Open Hall', address: '' },
    ],
  });
  (nightsApi.listRooms as jest.Mock).mockImplementation((venueId: string) => {
    if (venueId === 'v1') {
      return Promise.resolve({
        data: [{ id: 'r1', venue_id: 'v1', name: 'Main' }],
      });
    }
    return Promise.resolve({
      data: [{ id: 'r2', venue_id: 'v2', name: 'Downstairs' }],
    });
  });
  (nightsApi.listRoomTables as jest.Mock).mockImplementation((roomId: string) => {
    if (roomId === 'r1') {
      return Promise.resolve({
        data: [{ id: 't1', room_id: 'r1', label: 'T1', max_players: 6 }],
      });
    }
    return Promise.resolve({
      data: [{ id: 't2', room_id: 'r2', label: 'T2', max_players: 4 }],
    });
  });
}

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
      data: [{ id: 't1', room_id: 'r1', label: 'T1', max_players: 6 }],
    });
  });

  it('notifies the parent once when the parent updates on each selection', async () => {
    function Harness() {
      const [, setCount] = useState(0);
      return (
        <VenuePicker
          organizationId="org1"
          occurrenceId="occ-1"
          onSelect={() => setCount((count) => count + 1)}
        />
      );
    }

    render(<Harness />);

    await waitFor(() => {
      expect(screen.getByText('Hall → Basement → T1')).toBeInTheDocument();
    });
  });

  it('auto-selects a single child at each level', async () => {
    render(
      <VenuePicker organizationId="org1" occurrenceId="occ-1" onSelect={onSelect} />
    );

    await waitFor(() => {
      expect(onSelect).toHaveBeenCalledWith('t1', 'Hall → Basement → T1', 6);
    });

    expect(screen.getByText('Hall → Basement → T1')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'changeLocation' })).toBeInTheDocument();
    expect(screen.queryByRole('combobox')).not.toBeInTheDocument();
  });

  it('hides tables outside the series allow-list', async () => {
    (nightsApi.listRoomTables as jest.Mock).mockResolvedValue({
      data: [
        { id: 't1', room_id: 'r1', label: 'T1', max_players: 6 },
        { id: 't2', room_id: 'r1', label: 'T2', max_players: 4 },
      ],
    });

    render(
      <VenuePicker
        organizationId="org1"
        occurrenceId="occ-1"
        allowedRoomTableIds={['t2']}
        onSelect={onSelect}
      />
    );

    await waitFor(() => {
      expect(onSelect).toHaveBeenCalledWith('t2', 'Hall → Basement → T2', 4);
    });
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

    expect(onSelect).not.toHaveBeenCalledWith('t1', expect.any(String), expect.any(Number));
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

    expect(onSelect).not.toHaveBeenCalledWith('t1', expect.any(String), expect.any(Number));
  });

  it('marks a closed table option disabled', async () => {
    (nightsApi.listRoomTables as jest.Mock).mockResolvedValue({
      data: [
        { id: 't1', room_id: 'r1', label: 'T1', max_players: 6 },
        { id: 't2', room_id: 'r1', label: 'T2', max_players: 4 },
      ],
    });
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
      expect(onSelect).toHaveBeenCalledWith('t2', expect.any(String), 4);
    });

    fireEvent.click(screen.getByRole('button', { name: 'changeLocation' }));

    const closedTable = screen.getByRole('radio', { name: /T1/ });
    expect(closedTable).toBeDisabled();
    expect(screen.getByRole('radio', { name: /T2/ })).toHaveAttribute('aria-checked', 'true');
  });

  it('labels a venue as full when all tables are taken before opening it', async () => {
    (nightsApi.takenTablesForOccurrence as jest.Mock).mockResolvedValue({
      data: { room_table_ids: ['t1'] },
    });

    render(
      <VenuePicker organizationId="org1" occurrenceId="occ-1" onSelect={onSelect} />
    );

    await waitForVenueOption('v1');

    const venueSelect = screen.getAllByRole('combobox')[0];
    const fullOption = Array.from(venueSelect.querySelectorAll('option')).find(
      (el) => el.getAttribute('value') === 'v1'
    );
    expect(fullOption?.textContent).toContain('full');
  });

  it('labels a room as full when all its tables are taken', async () => {
    (nightsApi.listRoomTables as jest.Mock).mockResolvedValue({
      data: [
        { id: 't1', room_id: 'r1', label: 'T1', max_players: 6 },
        { id: 't2', room_id: 'r1', label: 'T2', max_players: 4 },
      ],
    });
    (nightsApi.takenTablesForOccurrence as jest.Mock).mockResolvedValue({
      data: { room_table_ids: ['t1', 't2'] },
    });

    render(
      <VenuePicker organizationId="org1" occurrenceId="occ-1" onSelect={onSelect} />
    );

    await waitForVenueOption('v1');
    fireEvent.change(screen.getAllByRole('combobox')[0], { target: { value: 'v1' } });

    await waitFor(() => {
      const roomSelect = screen.getAllByRole('combobox')[1];
      const roomOption = Array.from(roomSelect.querySelectorAll('option')).find(
        (el) => el.getAttribute('value') === 'r1'
      );
      expect(roomOption?.textContent).toContain('full');
    });
  });

  it('auto-selects the only open venue when another is full', async () => {
    wireTwoVenueLayout();
    (nightsApi.takenTablesForOccurrence as jest.Mock).mockResolvedValue({
      data: { room_table_ids: ['t1'] },
    });

    render(
      <VenuePicker organizationId="org1" occurrenceId="occ-1" onSelect={onSelect} />
    );

    await waitFor(() => {
      expect(onSelect).toHaveBeenCalledWith('t2', 'Open Hall → Downstairs → T2', 4);
    });
  });

  it('does not auto-select venue when two venues have open tables', async () => {
    wireTwoVenueLayout();

    render(
      <VenuePicker organizationId="org1" occurrenceId="occ-1" onSelect={onSelect} />
    );

    await waitFor(() => {
      expect(nightsApi.listVenues).toHaveBeenCalled();
    });

    const venueSelect = screen.getAllByRole('combobox')[0] as HTMLSelectElement;
    expect(venueSelect.value).toBe('');
    expect(onSelect).not.toHaveBeenCalled();
  });

  it('auto-selects the only open table among taken and closed siblings', async () => {
    (nightsApi.listRoomTables as jest.Mock).mockResolvedValue({
      data: [
        { id: 't1', room_id: 'r1', label: 'T1', max_players: 6 },
        { id: 't2', room_id: 'r1', label: 'T2', max_players: 4 },
        { id: 't3', room_id: 'r1', label: 'T3', max_players: 5 },
      ],
    });
    (nightsApi.takenTablesForOccurrence as jest.Mock).mockResolvedValue({
      data: { room_table_ids: ['t1'] },
    });
    (nightsApi.blockedResourcesForOccurrence as jest.Mock).mockResolvedValue({
      data: { venue_ids: [], room_ids: [], room_table_ids: ['t2'] },
    });

    render(
      <VenuePicker organizationId="org1" occurrenceId="occ-1" onSelect={onSelect} />
    );

    await waitFor(() => {
      expect(onSelect).toHaveBeenCalledWith('t3', 'Hall → Basement → T3', 5);
    });
  });

  it('keeps admin-closed venue disabled with closed label', async () => {
    wireTwoVenueLayout();
    (nightsApi.blockedResourcesForOccurrence as jest.Mock).mockResolvedValue({
      data: {
        venue_ids: ['v1'],
        room_ids: [],
        room_table_ids: [],
      },
    });

    render(
      <VenuePicker organizationId="org1" occurrenceId="occ-1" onSelect={onSelect} />
    );

    await waitFor(() => {
      expect(onSelect).toHaveBeenCalledWith('t2', 'Open Hall → Downstairs → T2', 4);
    });

    fireEvent.click(screen.getByRole('button', { name: 'changeLocation' }));
    await waitForVenueOption('v1');

    const venueSelect = screen.getAllByRole('combobox')[0];
    const closedOption = Array.from(venueSelect.querySelectorAll('option')).find(
      (el) => el.getAttribute('value') === 'v1'
    );
    expect(closedOption?.textContent).toContain('closed');
    expect(closedOption).toBeDisabled();
    expect(venueSelect.querySelector('optgroup[label="locationGroupClosed"]')).toBeTruthy();
  });

  it('treats currentRoomTableId as open while editing', async () => {
    (nightsApi.takenTablesForOccurrence as jest.Mock).mockResolvedValue({
      data: { room_table_ids: ['t1'] },
    });

    render(
      <VenuePicker
        organizationId="org1"
        occurrenceId="occ-1"
        currentRoomTableId="t1"
        onSelect={onSelect}
      />
    );

    await waitFor(() => {
      expect(onSelect).toHaveBeenCalledWith('t1', 'Hall → Basement → T1', 6);
    });

    fireEvent.click(screen.getByRole('button', { name: 'changeLocation' }));
    await waitForVenueOption('v1');
    const venueSelect = screen.getAllByRole('combobox')[0];
    const venueOption = Array.from(venueSelect.querySelectorAll('option')).find(
      (el) => el.getAttribute('value') === 'v1'
    );
    expect(venueOption?.textContent).not.toContain('full');
  });
});