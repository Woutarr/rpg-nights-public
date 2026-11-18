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
    if (!occurrenceId) return;
    nightsApi.takenTablesForOccurrence(occurrenceId).then((res) => {
      if (res.data) setTakenIds(new Set(res.data.room_table_ids));
    });
  }, [occurrenceId]);

  useEffect(() => {
    if (venues.length === 1 && organizationId && !venueId) setVenueId(venues[0].id);
  }, [venues, organizationId, venueId]);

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
    if (rooms.length === 1 && venueId && !roomId) setRoomId(rooms[0].id);
  }, [rooms, venueId, roomId]);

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
    if (tables.length === 1 && roomId && !tableId) {
      const only = tables[0];
      if (!takenIds.has(only.id)) setTableId(only.id);
    }
  }, [tables, roomId, tableId, takenIds]);

  const pathLabel = useMemo(() => {
    const venue = venues.find((v) => v.id === venueId);
    const room = rooms.find((r) => r.id === roomId);
    const table = tables.find((tb) => tb.id === tableId);
    if (!venue || !room || !table) return '';
    return `${venue.name} → ${room.name} → ${table.label}`;
  }, [venues, rooms, tables, venueId, roomId, tableId]);

  useEffect(() => {
    if (tableId && pathLabel) onSelect(tableId, pathLabel);
  }, [tableId, pathLabel, onSelect]);

  const tableOptions = tables.map((tb) => ({
    value: tb.id,
    label: takenIds.has(tb.id) ? `${tb.label} (${t('taken')})` : tb.label,
    disabled: takenIds.has(tb.id),
  }));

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
          options={venues.map((v) => ({ value: v.id, label: v.name }))}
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
          options={rooms.map((r) => ({ value: r.id, label: r.name }))}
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
