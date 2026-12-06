'use client';

import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useTranslations } from 'next-intl';
import { Select, SelectOption, SelectOptionGroup } from '@/components/ui';
import { nightsApi, Venue, Room, RoomTable } from '@/lib/api';
import { cn } from '@/lib/utils';

type VenueRoomStatus = 'open' | 'full' | 'closed';

interface VenuePickerProps {
  organizationId: string;
  occurrenceId: string;
  allowedRoomTableIds?: string[] | null;
  /** Draft/session table id — excluded from taken checks while editing */
  currentRoomTableId?: string | null;
  onSelect: (roomTableId: string, pathLabel: string, maxPlayers: number) => void;
  tableError?: string;
  onClearTableError?: () => void;
}

interface PlaceChoice {
  id: string;
  name: string;
  status: VenueRoomStatus;
  open: number;
  total: number;
}

export function VenuePicker({
  organizationId,
  occurrenceId,
  allowedRoomTableIds = null,
  currentRoomTableId = null,
  onSelect,
  tableError,
  onClearTableError,
}: VenuePickerProps) {
  const t = useTranslations('Nights');
  const [venues, setVenues] = useState<Venue[]>([]);
  const [roomsByVenue, setRoomsByVenue] = useState<Map<string, Room[]>>(new Map());
  const [tablesByRoom, setTablesByRoom] = useState<Map<string, RoomTable[]>>(new Map());
  const [treeLoaded, setTreeLoaded] = useState(false);
  const [takenIds, setTakenIds] = useState<Set<string>>(new Set());
  const [blockedVenueIds, setBlockedVenueIds] = useState<Set<string>>(new Set());
  const [blockedRoomIds, setBlockedRoomIds] = useState<Set<string>>(new Set());
  const [blockedTableIds, setBlockedTableIds] = useState<Set<string>>(new Set());
  const [occurrenceConstraintsLoaded, setOccurrenceConstraintsLoaded] = useState(false);

  const [venueId, setVenueId] = useState('');
  const [roomId, setRoomId] = useState('');
  const [tableId, setTableId] = useState('');
  const [editingLocation, setEditingLocation] = useState(false);
  const onSelectRef = useRef(onSelect);
  const notifiedSelection = useRef('');
  onSelectRef.current = onSelect;

  const allowedTableSet = useMemo(() => {
    if (allowedRoomTableIds == null) return null;
    return new Set(allowedRoomTableIds);
  }, [allowedRoomTableIds]);

  const constraintsReady = treeLoaded && occurrenceConstraintsLoaded;

  useEffect(() => {
    if (!organizationId) {
      setVenues([]);
      setRoomsByVenue(new Map());
      setTablesByRoom(new Map());
      setTreeLoaded(false);
      return;
    }
    let cancelled = false;
    setTreeLoaded(false);
    (async () => {
      const vRes = await nightsApi.listVenues(organizationId);
      const venueList = vRes.data ?? [];
      const nextRoomsByVenue = new Map<string, Room[]>();
      const nextTablesByRoom = new Map<string, RoomTable[]>();
      await Promise.all(
        venueList.map(async (venue) => {
          const roomsRes = await nightsApi.listRooms(venue.id);
          const roomList = roomsRes.data ?? [];
          nextRoomsByVenue.set(venue.id, roomList);
          await Promise.all(
            roomList.map(async (room) => {
              const tablesRes = await nightsApi.listRoomTables(room.id);
              nextTablesByRoom.set(room.id, tablesRes.data ?? []);
            })
          );
        })
      );
      if (!cancelled) {
        setVenues(venueList);
        setRoomsByVenue(nextRoomsByVenue);
        setTablesByRoom(nextTablesByRoom);
        setTreeLoaded(true);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [organizationId]);

  useEffect(() => {
    if (!occurrenceId) {
      setTakenIds(new Set());
      setBlockedVenueIds(new Set());
      setBlockedRoomIds(new Set());
      setBlockedTableIds(new Set());
      setOccurrenceConstraintsLoaded(false);
      return;
    }
    setOccurrenceConstraintsLoaded(false);
    Promise.all([
      nightsApi.takenTablesForOccurrence(occurrenceId),
      nightsApi.blockedResourcesForOccurrence(occurrenceId),
    ]).then(([takenRes, blockedRes]) => {
      if (takenRes.data) {
        setTakenIds(new Set(takenRes.data.room_table_ids));
      }
      if (blockedRes.data) {
        setBlockedVenueIds(new Set(blockedRes.data.venue_ids));
        setBlockedRoomIds(new Set(blockedRes.data.room_ids));
        setBlockedTableIds(new Set(blockedRes.data.room_table_ids));
      }
      setOccurrenceConstraintsLoaded(true);
    });
  }, [occurrenceId]);

  const isTableInScope = useCallback(
    (tableId: string) => {
      if (!allowedTableSet) return true;
      return allowedTableSet.has(tableId);
    },
    [allowedTableSet]
  );

  const isTableBlocked = useCallback(
    (tableId: string, roomId: string, venueId: string) =>
      blockedTableIds.has(tableId) ||
      blockedRoomIds.has(roomId) ||
      blockedVenueIds.has(venueId),
    [blockedTableIds, blockedRoomIds, blockedVenueIds]
  );

  const isTableTaken = useCallback(
    (id: string) => takenIds.has(id) && id !== currentRoomTableId,
    [takenIds, currentRoomTableId]
  );

  const isTableOpen = useCallback(
    (table: RoomTable, room: Room, venue: Venue) => {
      if (!isTableInScope(table.id)) return false;
      if (isTableBlocked(table.id, room.id, venue.id)) return false;
      if (isTableTaken(table.id)) return false;
      return true;
    },
    [isTableInScope, isTableBlocked, isTableTaken]
  );

  const tablesForRoomInScope = useCallback(
    (roomId: string) => {
      const tables = tablesByRoom.get(roomId) ?? [];
      if (!allowedTableSet) return tables;
      return tables.filter((tb) => allowedTableSet.has(tb.id));
    },
    [tablesByRoom, allowedTableSet]
  );

  const roomHasInScopeTable = useCallback(
    (roomId: string) => tablesForRoomInScope(roomId).length > 0,
    [tablesForRoomInScope]
  );

  const venueStatus = useCallback(
    (venue: Venue): VenueRoomStatus => {
      if (blockedVenueIds.has(venue.id)) return 'closed';
      const rooms = roomsByVenue.get(venue.id) ?? [];
      const inScopeTables: { table: RoomTable; room: Room }[] = [];
      for (const room of rooms) {
        for (const table of tablesForRoomInScope(room.id)) {
          inScopeTables.push({ table, room });
        }
      }
      if (inScopeTables.length === 0) return 'closed';
      if (inScopeTables.some(({ table, room }) => isTableOpen(table, room, venue))) {
        return 'open';
      }
      const allBlocked = inScopeTables.every(({ table, room }) =>
        isTableBlocked(table.id, room.id, venue.id)
      );
      if (allBlocked) return 'closed';
      return 'full';
    },
    [blockedVenueIds, roomsByVenue, tablesForRoomInScope, isTableOpen, isTableBlocked]
  );

  const roomStatus = useCallback(
    (room: Room, venue: Venue): VenueRoomStatus => {
      if (blockedRoomIds.has(room.id) || blockedVenueIds.has(venue.id)) return 'closed';
      const inScopeTables = tablesForRoomInScope(room.id);
      if (inScopeTables.length === 0) return 'closed';
      if (inScopeTables.some((table) => isTableOpen(table, room, venue))) return 'open';
      const allBlocked = inScopeTables.every((table) =>
        isTableBlocked(table.id, room.id, venue.id)
      );
      if (allBlocked) return 'closed';
      return 'full';
    },
    [
      blockedRoomIds,
      blockedVenueIds,
      tablesForRoomInScope,
      isTableOpen,
      isTableBlocked,
    ]
  );

  const visibleVenues = useMemo(() => {
    return venues.filter((v) => {
      const rooms = roomsByVenue.get(v.id) ?? [];
      if (!allowedTableSet) return true;
      return rooms.some((r) => roomHasInScopeTable(r.id));
    });
  }, [venues, roomsByVenue, allowedTableSet, roomHasInScopeTable]);

  const visibleRooms = useMemo(() => {
    if (!venueId) return [];
    const rooms = roomsByVenue.get(venueId) ?? [];
    if (!allowedTableSet) return rooms;
    return rooms.filter((r) => roomHasInScopeTable(r.id));
  }, [venueId, roomsByVenue, allowedTableSet, roomHasInScopeTable]);

  const visibleTables = useMemo(() => {
    if (!roomId) return [];
    return tablesForRoomInScope(roomId);
  }, [roomId, tablesForRoomInScope]);

  const countVenueTables = useCallback(
    (venue: Venue) => {
      let open = 0;
      let total = 0;
      for (const room of roomsByVenue.get(venue.id) ?? []) {
        for (const table of tablesForRoomInScope(room.id)) {
          total += 1;
          if (isTableOpen(table, room, venue)) open += 1;
        }
      }
      return { open, total };
    },
    [roomsByVenue, tablesForRoomInScope, isTableOpen]
  );

  const countRoomTables = useCallback(
    (room: Room, venue: Venue) => {
      const tables = tablesForRoomInScope(room.id);
      const open = tables.filter((table) => isTableOpen(table, room, venue)).length;
      return { open, total: tables.length };
    },
    [tablesForRoomInScope, isTableOpen]
  );

  const placeLabel = useCallback(
    (name: string, status: VenueRoomStatus, open: number) => {
      if (status === 'closed') return `${name} · ${t('closed')}`;
      if (status === 'full') return `${name} · ${t('full')}`;
      return `${name} · ${t('tablesFree', { count: open })}`;
    },
    [t]
  );

  const groupChoices = useCallback(
    (choices: PlaceChoice[]): { options: SelectOption[]; groups?: SelectOptionGroup[] } => {
      const toOption = (choice: PlaceChoice): SelectOption => ({
        value: choice.id,
        label: placeLabel(choice.name, choice.status, choice.open),
        disabled: choice.status === 'closed',
      });
      const present = new Set(choices.map((choice) => choice.status));
      if (present.size <= 1) {
        return { options: choices.map(toOption) };
      }
      const order: VenueRoomStatus[] = ['open', 'full', 'closed'];
      const groupLabel: Record<VenueRoomStatus, string> = {
        open: t('locationGroupAvailable'),
        full: t('locationGroupFull'),
        closed: t('locationGroupClosed'),
      };
      return {
        options: [],
        groups: order
          .filter((status) => present.has(status))
          .map((status) => ({
            label: groupLabel[status],
            options: choices.filter((choice) => choice.status === status).map(toOption),
          })),
      };
    },
    [placeLabel, t]
  );

  const locateTable = useCallback(
    (id: string) => {
      for (const venue of venues) {
        for (const room of roomsByVenue.get(venue.id) ?? []) {
          const table = (tablesByRoom.get(room.id) ?? []).find((tb) => tb.id === id);
          if (table) return { venue, room, table };
        }
      }
      return null;
    },
    [venues, roomsByVenue, tablesByRoom]
  );

  useEffect(() => {
    if (!constraintsReady) return;
    if (venueId && blockedVenueIds.has(venueId)) {
      setVenueId('');
      setRoomId('');
      setTableId('');
      return;
    }
    if (roomId && blockedRoomIds.has(roomId)) {
      setRoomId('');
      setTableId('');
      return;
    }
    if (tableId) {
      const blocked = blockedTableIds.has(tableId);
      const taken = isTableTaken(tableId);
      if (blocked || taken) setTableId('');
    }
  }, [
    constraintsReady,
    venueId,
    roomId,
    tableId,
    blockedVenueIds,
    blockedRoomIds,
    blockedTableIds,
    isTableTaken,
  ]);

  const openVenues = useMemo(() => {
    return visibleVenues.filter((v) => venueStatus(v) === 'open');
  }, [visibleVenues, venueStatus]);

  useEffect(() => {
    if (!constraintsReady || venueId) return;
    if (currentRoomTableId) {
      const located = locateTable(currentRoomTableId);
      if (located && isTableOpen(located.table, located.room, located.venue)) {
        setVenueId(located.venue.id);
        setRoomId(located.room.id);
        setTableId(located.table.id);
        return;
      }
    }
    if (openVenues.length === 1) setVenueId(openVenues[0].id);
  }, [
    constraintsReady,
    venueId,
    openVenues,
    currentRoomTableId,
    locateTable,
    isTableOpen,
  ]);

  const selectedVenue = useMemo(
    () => visibleVenues.find((v) => v.id === venueId),
    [visibleVenues, venueId]
  );

  const openRooms = useMemo(() => {
    if (!selectedVenue) return [];
    return visibleRooms.filter((r) => roomStatus(r, selectedVenue) === 'open');
  }, [visibleRooms, selectedVenue, roomStatus]);

  useEffect(() => {
    if (!constraintsReady || !venueId || roomId) return;
    if (openRooms.length === 1) setRoomId(openRooms[0].id);
  }, [constraintsReady, venueId, roomId, openRooms]);

  const openTables = useMemo(() => {
    if (!selectedVenue || !roomId) return [];
    const room = visibleRooms.find((r) => r.id === roomId);
    if (!room) return [];
    return visibleTables.filter((tb) => isTableOpen(tb, room, selectedVenue));
  }, [selectedVenue, roomId, visibleRooms, visibleTables, isTableOpen]);

  useEffect(() => {
    if (!constraintsReady || !roomId || tableId) return;
    if (openTables.length === 1) setTableId(openTables[0].id);
  }, [constraintsReady, roomId, tableId, openTables]);

  const pathLabel = useMemo(() => {
    const venue = visibleVenues.find((v) => v.id === venueId);
    const room = visibleRooms.find((r) => r.id === roomId);
    const table = visibleTables.find((tb) => tb.id === tableId);
    if (!venue || !room || !table) return '';
    return `${venue.name} → ${room.name} → ${table.label}`;
  }, [visibleVenues, visibleRooms, visibleTables, venueId, roomId, tableId]);

  const isTableUnavailable = useCallback(
    (id: string) => {
      if (!selectedVenue || !roomId) return true;
      const room = visibleRooms.find((r) => r.id === roomId);
      const table = visibleTables.find((tb) => tb.id === id);
      if (!room || !table) return true;
      return !isTableOpen(table, room, selectedVenue);
    },
    [selectedVenue, roomId, visibleRooms, visibleTables, isTableOpen]
  );

  useEffect(() => {
    if (!tableId || !pathLabel || isTableUnavailable(tableId)) {
      if (!tableId) notifiedSelection.current = '';
      return;
    }
    const table = visibleTables.find((tb) => tb.id === tableId);
    if (!table) return;
    const signature = `${tableId}|${pathLabel}|${table.max_players}`;
    if (notifiedSelection.current === signature) return;
    notifiedSelection.current = signature;
    onSelectRef.current(tableId, pathLabel, table.max_players);
  }, [tableId, pathLabel, visibleTables, isTableUnavailable]);

  const venueChoices = useMemo<PlaceChoice[]>(() => {
    return visibleVenues.map((venue) => {
      const counts = countVenueTables(venue);
      return {
        id: venue.id,
        name: venue.name,
        status: venueStatus(venue),
        open: counts.open,
        total: counts.total,
      };
    });
  }, [visibleVenues, countVenueTables, venueStatus]);

  const roomChoices = useMemo<PlaceChoice[]>(() => {
    if (!selectedVenue) return [];
    return visibleRooms.map((room) => {
      const counts = countRoomTables(room, selectedVenue);
      return {
        id: room.id,
        name: room.name,
        status: roomStatus(room, selectedVenue),
        open: counts.open,
        total: counts.total,
      };
    });
  }, [visibleRooms, selectedVenue, countRoomTables, roomStatus]);

  const venueField = useMemo(() => groupChoices(venueChoices), [groupChoices, venueChoices]);
  const roomField = useMemo(() => groupChoices(roomChoices), [groupChoices, roomChoices]);

  const selectedVenueChoice = venueChoices.find((choice) => choice.id === venueId);
  const selectedRoomChoice = roomChoices.find((choice) => choice.id === roomId);

  const orderedTables = useMemo(() => {
    const rank = (id: string) => {
      if (blockedTableIds.has(id)) return 2;
      if (isTableTaken(id)) return 1;
      return 0;
    };
    return [...visibleTables].sort((a, b) => rank(a.id) - rank(b.id));
  }, [visibleTables, blockedTableIds, isTableTaken]);

  const singleOpenPath =
    constraintsReady &&
    openVenues.length === 1 &&
    openRooms.length === 1 &&
    openTables.length === 1 &&
    Boolean(pathLabel);

  const showEditor = !singleOpenPath || editingLocation || Boolean(tableError);

  return (
    <div className="rounded-lg border border-slate-200 dark:border-slate-700 p-3 space-y-3">
      <p className="text-sm font-medium text-slate-800 dark:text-slate-200">
        {t('locationStep')}
      </p>
      {!showEditor && pathLabel && (
        <div className="flex items-center justify-between gap-3">
          <p className="text-sm text-slate-800 dark:text-slate-100">{pathLabel}</p>
          <button
            type="button"
            className="shrink-0 text-sm font-medium text-ludis-primary hover:underline"
            onClick={() => setEditingLocation(true)}
          >
            {t('changeLocation')}
          </button>
        </div>
      )}
      {showEditor && (
        <div className="space-y-3">
          <Select
            label={t('venue')}
            name="venue"
            value={venueId}
            onChange={(e) => {
              setVenueId(e.target.value);
              setRoomId('');
              setTableId('');
            }}
            options={venueField.options}
            groups={venueField.groups}
            helperText={
              selectedVenueChoice
                ? t('tablesFreeOf', {
                    open: selectedVenueChoice.open,
                    total: selectedVenueChoice.total,
                  })
                : undefined
            }
            placeholder="—"
            disabled={!organizationId || !treeLoaded}
          />
          {venueId && (
            <Select
              label={t('room')}
              name="room"
              value={roomId}
              onChange={(e) => {
                setRoomId(e.target.value);
                setTableId('');
              }}
              options={roomField.options}
              groups={roomField.groups}
              helperText={
                selectedRoomChoice
                  ? t('tablesFreeOf', {
                      open: selectedRoomChoice.open,
                      total: selectedRoomChoice.total,
                    })
                  : undefined
              }
              placeholder="—"
            />
          )}
          {roomId && (
            <div className="space-y-1">
              <p className="text-sm font-medium text-slate-600 dark:text-slate-300">
                {t('table')}
              </p>
              <div
                id="roomTable"
                role="radiogroup"
                aria-label={t('table')}
                aria-invalid={tableError ? 'true' : 'false'}
                aria-describedby={tableError ? 'roomTable-error' : undefined}
                className="space-y-2"
              >
                {orderedTables.map((tb) => {
                  const closed = blockedTableIds.has(tb.id);
                  const taken = isTableTaken(tb.id);
                  const unavailable = closed || taken;
                  const selected = tableId === tb.id;
                  const suffix = closed ? t('closed') : taken ? t('taken') : null;
                  return (
                    <button
                      key={tb.id}
                      type="button"
                      role="radio"
                      aria-checked={selected}
                      disabled={unavailable}
                      onClick={() => {
                        onClearTableError?.();
                        setTableId(tb.id);
                      }}
                      className={cn(
                        'flex w-full items-center justify-between gap-3 rounded-lg border px-3 py-2 text-left min-h-[44px]',
                        unavailable &&
                          'cursor-not-allowed opacity-60 bg-slate-50 dark:bg-slate-800/40 border-slate-200 dark:border-slate-700',
                        !unavailable &&
                          selected &&
                          'border-ludis-primary bg-ludis-primary/10',
                        !unavailable &&
                          !selected &&
                          'border-slate-300 bg-white hover:border-slate-400 dark:border-slate-600 dark:bg-ludis-card dark:hover:border-slate-500'
                      )}
                    >
                      <span className="min-w-0">
                        <span
                          className={cn(
                            'block text-sm font-medium text-slate-900 dark:text-white',
                            unavailable && 'text-slate-500 line-through dark:text-slate-400'
                          )}
                        >
                          {tb.label}
                        </span>
                        <span className="block text-xs text-slate-500 dark:text-slate-400">
                          {t('tableSeats', { count: tb.max_players })}
                        </span>
                      </span>
                      {suffix && (
                        <span className="shrink-0 text-xs font-medium text-slate-500 dark:text-slate-400">
                          {suffix}
                        </span>
                      )}
                    </button>
                  );
                })}
              </div>
              {tableError && (
                <p id="roomTable-error" className="mt-1 text-sm text-red-500">
                  {tableError}
                </p>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}