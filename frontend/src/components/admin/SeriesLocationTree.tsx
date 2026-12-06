'use client';

import { useEffect, useMemo, useRef, useState } from 'react';
import { useTranslations } from 'next-intl';
import { Badge } from '@/components/ui';
import { cn } from '@/lib/utils';
import type { VenueTreeNode } from '@/components/admin/OccurrenceResourceTree';

export type SeriesLocationTreeProps = {
  tree: VenueTreeNode[];
  selectedTableIds: Set<string>;
  onChange: (next: Set<string>) => void;
};

type CheckState = 'checked' | 'unchecked' | 'partial';

function tableIdsForRoom(room: VenueTreeNode['rooms'][number]): string[] {
  return room.tables.map((t) => t.id);
}

function tableIdsForVenue(venue: VenueTreeNode): string[] {
  return venue.rooms.flatMap((r) => tableIdsForRoom(r));
}

function selectionState(selected: Set<string>, ids: string[]): CheckState {
  if (!ids.length) return 'unchecked';
  const on = ids.filter((id) => selected.has(id)).length;
  if (on === 0) return 'unchecked';
  if (on === ids.length) return 'checked';
  return 'partial';
}

function TriCheckbox({
  state,
  disabled,
  onToggle,
  label,
  partialLabel,
}: {
  state: CheckState;
  disabled?: boolean;
  onToggle: () => void;
  label: React.ReactNode;
  partialLabel: string;
}) {
  const ref = useRef<HTMLInputElement>(null);
  useEffect(() => {
    if (ref.current) {
      ref.current.indeterminate = state === 'partial';
    }
  }, [state]);

  return (
    <label className="flex flex-wrap items-center gap-2 cursor-pointer min-w-0">
      <input
        ref={ref}
        type="checkbox"
        className="h-4 w-4 rounded border-slate-300 dark:border-slate-600"
        checked={state === 'checked'}
        disabled={disabled}
        onChange={onToggle}
      />
      <span className="truncate text-slate-700 dark:text-slate-200">{label}</span>
      {state === 'partial' ? (
        <Badge variant="default" className="text-xs">
          {partialLabel}
        </Badge>
      ) : null}
    </label>
  );
}

export function SeriesLocationTree({
  tree,
  selectedTableIds,
  onChange,
}: SeriesLocationTreeProps) {
  const t = useTranslations('Nights');
  const partialLabel = t('seriesLocationPartial');
  const [expandedVenues, setExpandedVenues] = useState<Set<string>>(new Set());
  const [expandedRooms, setExpandedRooms] = useState<Set<string>>(new Set());

  const allTableIds = useMemo(
    () => tree.flatMap((v) => tableIdsForVenue(v)),
    [tree]
  );

  const toggleTables = (ids: string[], nextOn: boolean) => {
    const next = new Set(selectedTableIds);
    if (nextOn) {
      ids.forEach((id) => next.add(id));
    } else {
      ids.forEach((id) => next.delete(id));
    }
    onChange(next);
  };

  const toggleParent = (ids: string[]) => {
    const state = selectionState(selectedTableIds, ids);
    if (state === 'checked') {
      toggleTables(ids, false);
    } else {
      toggleTables(ids, true);
    }
  };

  if (!tree.length) {
    return (
      <p className="text-sm text-slate-500 dark:text-slate-400">{t('noVenuesForOrg')}</p>
    );
  }

  return (
    <div className="rounded-lg border border-slate-200 dark:border-slate-700 divide-y divide-slate-100 dark:divide-slate-800 text-sm">
      {tree.map((venue) => {
        const venueTableIds = tableIdsForVenue(venue);
        const venueState = selectionState(selectedTableIds, venueTableIds);
        const venueExpanded = expandedVenues.has(venue.id);
        const venueDisabled = venueTableIds.length === 0;
        return (
          <div key={venue.id}>
            <div
              className={cn(
                'flex items-center gap-2 px-3 py-2',
                venueState === 'partial' && 'bg-slate-50/80 dark:bg-slate-800/40'
              )}
            >
              <button
                type="button"
                className="shrink-0 text-xs text-slate-500 w-5"
                aria-expanded={venueExpanded}
                onClick={() =>
                  setExpandedVenues((prev) => {
                    const n = new Set(prev);
                    if (n.has(venue.id)) n.delete(venue.id);
                    else n.add(venue.id);
                    return n;
                  })
                }
              >
                {venueExpanded ? '▾' : '▸'}
              </button>
              <TriCheckbox
                state={venueState}
                disabled={venueDisabled}
                onToggle={() => toggleParent(venueTableIds)}
                label={venue.name}
                partialLabel={partialLabel}
              />
            </div>
            {venueExpanded &&
              venue.rooms.map((room) => {
                const roomIds = tableIdsForRoom(room);
                const roomState = selectionState(selectedTableIds, roomIds);
                const roomExpanded = expandedRooms.has(room.id);
                const roomDisabled = roomIds.length === 0;
                return (
                  <div key={room.id}>
                    <div
                      className={cn(
                        'flex items-center gap-2 px-3 py-2 pl-8',
                        roomState === 'partial' && 'bg-slate-50/60 dark:bg-slate-800/30'
                      )}
                    >
                      <button
                        type="button"
                        className="shrink-0 text-xs text-slate-500 w-5"
                        aria-expanded={roomExpanded}
                        onClick={() =>
                          setExpandedRooms((prev) => {
                            const n = new Set(prev);
                            if (n.has(room.id)) n.delete(room.id);
                            else n.add(room.id);
                            return n;
                          })
                        }
                      >
                        {roomExpanded ? '▾' : '▸'}
                      </button>
                      <TriCheckbox
                        state={roomState}
                        disabled={roomDisabled}
                        onToggle={() => toggleParent(roomIds)}
                        label={room.name}
                        partialLabel={partialLabel}
                      />
                    </div>
                    {roomExpanded &&
                      room.tables.map((table) => (
                        <div
                          key={table.id}
                          className="flex items-center gap-2 px-3 py-1.5 pl-16"
                        >
                          <span className="w-5 shrink-0" aria-hidden />
                          <label className="flex items-center gap-2 cursor-pointer min-w-0">
                            <input
                              type="checkbox"
                              className="h-4 w-4 rounded border-slate-300 dark:border-slate-600"
                              checked={selectedTableIds.has(table.id)}
                              onChange={(e) =>
                                toggleTables([table.id], e.target.checked)
                              }
                            />
                            <span className="truncate text-slate-600 dark:text-slate-300">
                              {table.label}
                            </span>
                          </label>
                        </div>
                      ))}
                  </div>
                );
              })}
          </div>
        );
      })}
      {allTableIds.length > 0 && selectedTableIds.size === 0 ? (
        <p className="px-3 py-2 text-xs text-amber-700 dark:text-amber-300">
          {t('seriesLocationPickAtLeastOne')}
        </p>
      ) : null}
    </div>
  );
}