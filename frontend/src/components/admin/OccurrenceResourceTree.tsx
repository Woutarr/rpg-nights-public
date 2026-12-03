'use client';

import { useState } from 'react';
import { useTranslations } from 'next-intl';
import { Badge, Button } from '@/components/ui';
import type { NightResourceBlock } from '@/lib/api';
import { cn } from '@/lib/utils';

export type VenueTreeTable = { id: string; room_id: string; label: string };
export type VenueTreeRoom = {
  id: string;
  venue_id: string;
  name: string;
  tables: VenueTreeTable[];
};
export type VenueTreeNode = { id: string; name: string; rooms: VenueTreeRoom[] };

export type ResourceBlockTarget = {
  occurrenceId: string;
  kind: 'venue' | 'room' | 'table';
  resourceId: string;
  label: string;
};

export type ResourceReopenTarget = {
  occurrenceId: string;
  blockId: string;
  label: string;
};

function venueOwnBlock(blocks: NightResourceBlock[], venueId: string) {
  return blocks.find((b) => b.venue_id === venueId);
}

function roomOwnBlock(blocks: NightResourceBlock[], roomId: string) {
  return blocks.find((b) => b.room_id === roomId);
}

function tableOwnBlock(blocks: NightResourceBlock[], tableId: string) {
  return blocks.find((b) => b.room_table_id === tableId);
}

type RowProps = {
  name: string;
  depth: number;
  closed: boolean;
  parentClosed?: boolean;
  parentReason?: 'venue' | 'room';
  ownBlockId?: string;
  canExpand?: boolean;
  expanded?: boolean;
  onToggleExpand?: () => void;
  onClose?: () => void;
  onReopen?: () => void;
};

function ResourceRow({
  name,
  depth,
  closed,
  parentClosed,
  parentReason,
  ownBlockId,
  canExpand,
  expanded,
  onToggleExpand,
  onClose,
  onReopen,
}: RowProps) {
  const t = useTranslations('Nights');
  const indent = depth * 16;

  return (
    <div
      className={cn(
        'grid grid-cols-[minmax(0,1fr)_auto] sm:grid-cols-[minmax(0,1fr)_7rem_auto] items-center gap-x-3 gap-y-1 px-3 py-2 text-sm',
        depth > 0 && 'border-t border-slate-100 dark:border-slate-800/80'
      )}
      style={{ paddingLeft: `${12 + indent}px` }}
    >
      <span className="flex flex-wrap items-center gap-2 text-slate-700 dark:text-slate-200 min-w-0">
        {canExpand ? (
          <button
            type="button"
            className="shrink-0 text-xs text-slate-500 hover:text-slate-800 dark:hover:text-slate-200 w-5"
            aria-expanded={expanded}
            aria-label={expanded ? t('collapseNested') : t('expandNested')}
            onClick={onToggleExpand}
          >
            {expanded ? '▾' : '▸'}
          </button>
        ) : (
          <span className="w-5 shrink-0" aria-hidden />
        )}
        <span className="truncate">{name}</span>
        {closed ? (
          <Badge variant="default">
            {parentClosed
              ? parentReason === 'venue'
                ? t('closedByParentVenue')
                : t('closedByParentRoom')
              : t('venueClosedBadge')}
          </Badge>
        ) : null}
      </span>
      <span className="hidden sm:block" aria-hidden />
      {closed && ownBlockId && onReopen ? (
        <Button type="button" size="sm" variant="ghost" className="justify-self-end" onClick={onReopen}>
          {t('reopenVenue')}
        </Button>
      ) : !closed && !parentClosed && onClose ? (
        <Button type="button" size="sm" variant="ghost" className="justify-self-end" onClick={onClose}>
          {t('closeVenue')}
        </Button>
      ) : (
        <span className="justify-self-end w-16" aria-hidden />
      )}
    </div>
  );
}

type Props = {
  occurrenceId: string;
  venueTree: VenueTreeNode[];
  blocks: NightResourceBlock[] | undefined;
  onRequestBlock: (target: ResourceBlockTarget) => void;
  onRequestReopen: (target: ResourceReopenTarget) => void;
};

export function OccurrenceResourceTree({
  occurrenceId,
  venueTree,
  blocks,
  onRequestBlock,
  onRequestReopen,
}: Props) {
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});

  const toggle = (key: string) => {
    setExpanded((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  const blockList = blocks ?? [];

  return (
    <div className="border border-slate-200/80 dark:border-slate-700/80 rounded-md overflow-hidden bg-white dark:bg-ludis-card">
      {venueTree.map((venue) => {
        const venueKey = `${occurrenceId}:v:${venue.id}`;
        const venueBlock = venueOwnBlock(blockList, venue.id);
        const venueClosed = Boolean(venueBlock);
        const venueExpanded = expanded[venueKey] ?? false;
        const hasRooms = venue.rooms.length > 0;

        return (
          <div key={venue.id}>
            <ResourceRow
              name={venue.name}
              depth={0}
              closed={venueClosed}
              ownBlockId={venueBlock?.id}
              canExpand={hasRooms}
              expanded={venueExpanded}
              onToggleExpand={hasRooms ? () => toggle(venueKey) : undefined}
              onClose={() =>
                onRequestBlock({
                  occurrenceId,
                  kind: 'venue',
                  resourceId: venue.id,
                  label: venue.name,
                })
              }
              onReopen={
                venueBlock
                  ? () =>
                      onRequestReopen({
                        occurrenceId,
                        blockId: venueBlock.id,
                        label: venue.name,
                      })
                  : undefined
              }
            />
            {venueExpanded
              ? venue.rooms.map((room) => {
                  const roomKey = `${occurrenceId}:r:${room.id}`;
                  const roomState = venueClosed
                    ? { closed: true as const, parentVenue: true as const }
                    : roomOwnBlock(blockList, room.id)
                      ? {
                          closed: true as const,
                          parentVenue: false as const,
                          ownBlock: roomOwnBlock(blockList, room.id)!,
                        }
                      : { closed: false as const, parentVenue: false as const };
                  const roomExpanded = expanded[roomKey] ?? false;
                  const hasTables = room.tables.length > 0;
                  const roomOwn = roomState.closed && !roomState.parentVenue ? roomState.ownBlock : undefined;

                  return (
                    <div key={room.id}>
                      <ResourceRow
                        name={room.name}
                        depth={1}
                        closed={roomState.closed}
                        parentClosed={roomState.parentVenue}
                        parentReason="venue"
                        ownBlockId={roomOwn?.id}
                        canExpand={hasTables}
                        expanded={roomExpanded}
                        onToggleExpand={hasTables ? () => toggle(roomKey) : undefined}
                        onClose={
                          !roomState.closed
                            ? () =>
                                onRequestBlock({
                                  occurrenceId,
                                  kind: 'room',
                                  resourceId: room.id,
                                  label: room.name,
                                })
                            : undefined
                        }
                        onReopen={
                          roomOwn
                            ? () =>
                                onRequestReopen({
                                  occurrenceId,
                                  blockId: roomOwn.id,
                                  label: room.name,
                                })
                            : undefined
                        }
                      />
                      {roomExpanded
                        ? room.tables.map((table) => {
                            let tableClosed = false;
                            let parentVenue = false;
                            let parentRoom = false;
                            let tableBlock: NightResourceBlock | undefined;

                            if (venueClosed) {
                              tableClosed = true;
                              parentVenue = true;
                            } else if (roomOwnBlock(blockList, room.id)) {
                              tableClosed = true;
                              parentRoom = true;
                            } else {
                              tableBlock = tableOwnBlock(blockList, table.id);
                              tableClosed = Boolean(tableBlock);
                            }

                            return (
                              <ResourceRow
                                key={table.id}
                                name={table.label}
                                depth={2}
                                closed={tableClosed}
                                parentClosed={parentVenue || parentRoom}
                                parentReason={parentVenue ? 'venue' : 'room'}
                                ownBlockId={tableBlock?.id}
                                onClose={
                                  !tableClosed
                                    ? () =>
                                        onRequestBlock({
                                          occurrenceId,
                                          kind: 'table',
                                          resourceId: table.id,
                                          label: table.label,
                                        })
                                    : undefined
                                }
                                onReopen={
                                  tableBlock
                                    ? () =>
                                        onRequestReopen({
                                          occurrenceId,
                                          blockId: tableBlock.id,
                                          label: table.label,
                                        })
                                    : undefined
                                }
                              />
                            );
                          })
                        : null}
                    </div>
                  );
                })
              : null}
          </div>
        );
      })}
    </div>
  );
}