'use client';

import { useEffect, useMemo, useState } from 'react';
import { useTranslations } from 'next-intl';
import { Select } from '@/components/ui';
import { nightsApi, Venue, Room, RoomTable } from '@/lib/api';

interface VenuePickerProps {
  organizationId: string;
  occurrenceId: string;
  onSelect: (roomTableId: string, pathLabel: string) => void;
}

export function VenuePicker({ organizationId, occurrenceId, onSelect }: VenuePickerProps) {
  const t = useTranslations('Nights');
  const [venues, setVenues] = useState<Venue[]>([]);
  const [rooms, setRooms] = useState<Room[]>([]);
  const [tables, setTables] = useState<RoomTable[]>([]);
  const [takenIds, setTakenIds] = useState<Set<string>>(new Set());
  const [blockedVenueIds, setBlockedVenueIds] = useState<Set<string>>(new Set());
  const [blockedRoomIds, setBlockedRoomIds] = useState<Set<string>>(new Set());
  const [blockedTableIds, setBlockedTableIds] = useState<Set<string>>(new Set());
  const [occurrenceConstraintsLoaded, setOccurrenceConstraintsLoaded] = useState(false);

  const [venueId, setVenueId] = useState('');
  const [roomId, setRoomId] = useState('');
  const [tableId, setTableId] = useState('');

  useEffect(() => {
    if (!organizationId) return;
    nightsApi.listVenues(organizationId).then((res) => {
      if (res.data) setVenues(res.data);
    });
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

  useEffect(() => {
    if (!occurrenceConstraintsLoaded) return;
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
    if (
      tableId &&
      (blockedTableIds.has(tableId) || takenIds.has(tableId))
    ) {
      setTableId('');
    }
  }, [
    occurrenceConstraintsLoaded,
    venueId,
    roomId,
    tableId,
    blockedVenueIds,
    blockedRoomIds,
    blockedTableIds,
    takenIds,
  ]);

  const isTableUnavailable = (id: string) =>
    takenIds.has(id) || blockedTableIds.has(id);

  useEffect(() => {
    if (!occurrenceConstraintsLoaded) return;
    if (venues.length === 1 && organizationId && !venueId) {
      const only = venues[0];
      if (!blockedVenueIds.has(only.id)) setVenueId(only.id);
    }
  }, [venues, organizationId, venueId, blockedVenueIds, occurrenceConstraintsLoaded]);

  useEffect(() => {
    if (!venueId) {
      setRooms([]);
      return;
    }
    nightsApi.listRooms(venueId).then((res) => {
      if (res.data) setRooms(res.data);
    });
  }, [venueId]);

  useEffect(() => {
    if (!occurrenceConstraintsLoaded) return;
    if (rooms.length === 1 && venueId && !roomId) {
      const only = rooms[0];
      if (!blockedRoomIds.has(only.id)) setRoomId(only.id);
    }
  }, [rooms, venueId, roomId, blockedRoomIds, occurrenceConstraintsLoaded]);

  useEffect(() => {
    if (!roomId) {
      setTables([]);
      return;
    }
    nightsApi.listRoomTables(roomId).then((res) => {
      if (res.data) setTables(res.data);
    });
  }, [roomId]);

  useEffect(() => {
    if (!occurrenceConstraintsLoaded) return;
    if (tables.length === 1 && roomId && !tableId) {
      const only = tables[0];
      if (!isTableUnavailable(only.id)) setTableId(only.id);
    }
  }, [tables, roomId, tableId, takenIds, blockedTableIds, occurrenceConstraintsLoaded]);

  const pathLabel = useMemo(() => {
    const venue = venues.find((v) => v.id === venueId);
    const room = rooms.find((r) => r.id === roomId);
    const table = tables.find((tb) => tb.id === tableId);
    if (!venue || !room || !table) return '';
    return `${venue.name} → ${room.name} → ${table.label}`;
  }, [venues, rooms, tables, venueId, roomId, tableId]);

  useEffect(() => {
    if (tableId && pathLabel && !isTableUnavailable(tableId)) {
      onSelect(tableId, pathLabel);
    }
  }, [tableId, pathLabel, onSelect, takenIds, blockedTableIds]);

  const venueOptions = venues.map((v) => ({
    value: v.id,
    label: blockedVenueIds.has(v.id) ? `${v.name} (${t('closed')})` : v.name,
    disabled: blockedVenueIds.has(v.id),
  }));

  const roomOptions = rooms.map((r) => ({
    value: r.id,
    label: blockedRoomIds.has(r.id) ? `${r.name} (${t('closed')})` : r.name,
    disabled: blockedRoomIds.has(r.id),
  }));

  const tableOptions = tables.map((tb) => {
    const closed = blockedTableIds.has(tb.id);
    const taken = takenIds.has(tb.id);
    const suffix = closed ? t('closed') : taken ? t('taken') : null;
    return {
      value: tb.id,
      label: suffix ? `${tb.label} (${suffix})` : tb.label,
      disabled: closed || taken,
    };
  });

  return (
    <div className="rounded-lg border border-slate-200 dark:border-slate-700 p-3 space-y-2">
      <p className="text-sm font-medium text-slate-800 dark:text-slate-200">
        {t('locationStep')}
      </p>
      {pathLabel && (
        <p className="text-xs text-slate-600 dark:text-slate-300">
          {t('autoSelected', { path: pathLabel })}
        </p>
      )}
      <div className="space-y-2">
        <Select
          label={t('venue')}
          value={venueId}
          onChange={(e) => {
            setVenueId(e.target.value);
            setRoomId('');
            setTableId('');
          }}
          options={venueOptions}
          placeholder="—"
          disabled={!organizationId}
        />
        <Select
          label={t('room')}
          value={roomId}
          onChange={(e) => {
            setRoomId(e.target.value);
            setTableId('');
          }}
          options={roomOptions}
          placeholder="—"
          disabled={!venueId}
        />
        <Select
          label={t('table')}
          value={tableId}
          onChange={(e) => setTableId(e.target.value)}
          options={tableOptions}
          placeholder="—"
          disabled={!roomId}
        />
      </div>
    </div>
  );
}