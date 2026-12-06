'use client';

import { useCallback, useEffect, useState, type ReactNode } from 'react';
import { useTranslations } from 'next-intl';
import { Button, Input, Modal, ConfirmDialog } from '@/components/ui';
import { useAdminOrgScope } from '@/hooks/useAdminOrgScope';
import { AdminPageHeader } from '@/components/admin/AdminPageHeader';
import { OrgScopeEmptyState } from '@/components/admin/OrgScopeEmptyState';
import { useToast } from '@/contexts/ToastContext';
import {
  nightsApi,
  OrganizationSummary,
  Venue,
  Room,
  RoomTable,
} from '@/lib/api';

type VenueNode = Venue & {
  rooms: RoomNode[];
};

type RoomNode = Room & {
  tables: RoomTable[];
};

type EntityModal =
  | { kind: 'venue'; mode: 'add' | 'edit'; venueId?: string }
  | { kind: 'room'; mode: 'add' | 'edit'; venueId: string; roomId?: string }
  | { kind: 'table'; mode: 'add' | 'edit'; roomId: string; tableId?: string }
  | null;

type DeleteTarget =
  | { kind: 'venue'; id: string; name: string }
  | { kind: 'room'; id: string; name: string }
  | { kind: 'table'; id: string; label: string }
  | null;

const rowHoverClass =
  'rounded-md px-2 py-1.5 -mx-2 transition-colors hover:bg-slate-50 dark:hover:bg-slate-800/50';

async function loadVenueTree(organizationId: string): Promise<VenueNode[]> {
  const venuesRes = await nightsApi.listVenues(organizationId);
  if (!venuesRes.data?.length) return [];
  return Promise.all(
    venuesRes.data.map(async (venue) => {
      const roomsRes = await nightsApi.listRooms(venue.id);
      const rooms = await Promise.all(
        (roomsRes.data ?? []).map(async (room) => {
          const tablesRes = await nightsApi.listRoomTables(room.id);
          return { ...room, tables: tablesRes.data ?? [] };
        })
      );
      return { ...venue, rooms };
    })
  );
}

export default function AdminVenuesPage() {
  const t = useTranslations('Nights');
  const tCommon = useTranslations('Common');
  const { lockedOrgId, showOrgPicker } = useAdminOrgScope();
  const { showError } = useToast();
  const [, setOrganizations] = useState<OrganizationSummary[]>([]);
  const [organizationId, setOrganizationId] = useState('');
  const [tree, setTree] = useState<VenueNode[]>([]);
  const [isLoadingTree, setIsLoadingTree] = useState(false);

  const [entityModal, setEntityModal] = useState<EntityModal>(null);
  const [deleteTarget, setDeleteTarget] = useState<DeleteTarget>(null);
  const [venueName, setVenueName] = useState('');
  const [venueAddress, setVenueAddress] = useState('');
  const [roomName, setRoomName] = useState('');
  const [tableLabel, setTableLabel] = useState('');
  const [tableMaxPlayers, setTableMaxPlayers] = useState('6');
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    nightsApi.listOrganizations().then((r) => r.data && setOrganizations(r.data));
  }, []);

  useEffect(() => {
    if (lockedOrgId) setOrganizationId(lockedOrgId);
  }, [lockedOrgId]);

  const refreshTree = useCallback(async () => {
    if (!organizationId) {
      setTree([]);
      return;
    }
    setIsLoadingTree(true);
    const next = await loadVenueTree(organizationId);
    setTree(next);
    setIsLoadingTree(false);
  }, [organizationId]);

  useEffect(() => {
    void refreshTree();
  }, [refreshTree]);

  const closeEntityModal = () => {
    setEntityModal(null);
    setVenueName('');
    setVenueAddress('');
    setRoomName('');
    setTableLabel('');
    setTableMaxPlayers('6');
  };

  const openVenueModal = (mode: 'add' | 'edit', venue?: VenueNode) => {
    setVenueName(venue?.name ?? '');
    setVenueAddress(venue?.address ?? '');
    setEntityModal(
      mode === 'edit' && venue
        ? { kind: 'venue', mode: 'edit', venueId: venue.id }
        : { kind: 'venue', mode: 'add' }
    );
  };

  const openRoomModal = (
    mode: 'add' | 'edit',
    venueId: string,
    room?: RoomNode
  ) => {
    setRoomName(room?.name ?? '');
    setEntityModal(
      mode === 'edit' && room
        ? { kind: 'room', mode: 'edit', venueId, roomId: room.id }
        : { kind: 'room', mode: 'add', venueId }
    );
  };

  const openTableModal = (
    mode: 'add' | 'edit',
    roomId: string,
    table?: RoomTable
  ) => {
    setTableLabel(table?.label ?? '');
    setTableMaxPlayers(String(table?.max_players ?? 6));
    setEntityModal(
      mode === 'edit' && table
        ? { kind: 'table', mode: 'edit', roomId, tableId: table.id }
        : { kind: 'table', mode: 'add', roomId }
    );
  };

  const submitVenue = async () => {
    if (!organizationId || !venueName.trim() || !entityModal || entityModal.kind !== 'venue') {
      return;
    }
    setIsSubmitting(true);
    const trimmedName = venueName.trim();
    const trimmedAddress = venueAddress.trim();
    let res;
    if (entityModal.mode === 'add') {
      res = await nightsApi.createVenue({
        organization_id: organizationId,
        name: trimmedName,
        address: trimmedAddress || undefined,
      });
    } else if (entityModal.venueId) {
      res = await nightsApi.updateVenue(entityModal.venueId, {
        name: trimmedName,
        address: trimmedAddress,
      });
    }
    setIsSubmitting(false);
    if (res?.error) {
      showError(res.error.message);
      return;
    }
    await refreshTree();
    closeEntityModal();
  };

  const submitRoom = async () => {
    if (!roomName.trim() || !entityModal || entityModal.kind !== 'room') return;
    setIsSubmitting(true);
    const trimmed = roomName.trim();
    let res;
    if (entityModal.mode === 'add') {
      res = await nightsApi.createRoom({
        venue_id: entityModal.venueId,
        name: trimmed,
      });
    } else if (entityModal.roomId) {
      res = await nightsApi.updateRoom(entityModal.roomId, { name: trimmed });
    }
    setIsSubmitting(false);
    if (res?.error) {
      showError(res.error.message);
      return;
    }
    await refreshTree();
    closeEntityModal();
  };

  const submitTable = async () => {
    if (!tableLabel.trim() || !entityModal || entityModal.kind !== 'table') return;
    setIsSubmitting(true);
    const label = tableLabel.trim();
    const maxPlayers = Number(tableMaxPlayers) || 6;
    let res;
    if (entityModal.mode === 'add') {
      res = await nightsApi.createRoomTable({
        room_id: entityModal.roomId,
        label,
        max_players: maxPlayers,
      });
    } else if (entityModal.tableId) {
      res = await nightsApi.updateRoomTable(entityModal.tableId, {
        label,
        max_players: maxPlayers,
      });
    }
    setIsSubmitting(false);
    if (res?.error) {
      showError(res.error.message);
      return;
    }
    await refreshTree();
    closeEntityModal();
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    setIsSubmitting(true);
    let res;
    if (deleteTarget.kind === 'venue') {
      res = await nightsApi.deleteVenue(deleteTarget.id);
    } else if (deleteTarget.kind === 'room') {
      res = await nightsApi.deleteRoom(deleteTarget.id);
    } else {
      res = await nightsApi.deleteRoomTable(deleteTarget.id);
    }
    setIsSubmitting(false);
    if (res?.error) {
      showError(res.error.message);
      return;
    }
    setDeleteTarget(null);
    await refreshTree();
  };

  const modalFooter = (onSave: () => void, canSave: boolean) => (
    <div className="flex justify-end gap-3">
      <Button type="button" variant="ghost" onClick={closeEntityModal} disabled={isSubmitting}>
        {tCommon('cancel')}
      </Button>
      <Button type="button" onClick={onSave} disabled={!canSave || isSubmitting} isLoading={isSubmitting}>
        {tCommon('save')}
      </Button>
    </div>
  );

  const rowActions = (
    onEdit: () => void,
    onRemove: () => void,
    extra?: ReactNode
  ) => (
    <div className="flex flex-wrap items-center gap-1 shrink-0">
      {extra}
      <Button type="button" size="sm" variant="ghost" onClick={onEdit}>
        {tCommon('edit')}
      </Button>
      <Button type="button" size="sm" variant="ghost" onClick={onRemove}>
        {t('remove')}
      </Button>
    </div>
  );

  const venueModalOpen = entityModal?.kind === 'venue';
  const roomModalOpen = entityModal?.kind === 'room';
  const tableModalOpen = entityModal?.kind === 'table';

  const deleteTitle =
    deleteTarget?.kind === 'venue'
      ? t('confirmRemoveVenueTitle')
      : deleteTarget?.kind === 'room'
        ? t('confirmRemoveRoomTitle')
        : deleteTarget?.kind === 'table'
          ? t('confirmRemoveTableTitle')
          : '';

  const deleteMessage =
    deleteTarget?.kind === 'venue'
      ? t('confirmRemoveVenueMessage', { name: deleteTarget.name })
      : deleteTarget?.kind === 'room'
        ? t('confirmRemoveRoomMessage', { name: deleteTarget.name })
        : deleteTarget?.kind === 'table'
          ? t('confirmRemoveTableMessage', { label: deleteTarget.label })
          : '';

  return (
    <div className="space-y-6">
      <AdminPageHeader
        title={t('venuePath')}
        actions={
          organizationId ? (
            <Button size="sm" onClick={() => openVenueModal('add')}>
              {t('addVenue')}
            </Button>
          ) : null
        }
      />

      {showOrgPicker && !organizationId ? <OrgScopeEmptyState /> : null}

      {organizationId ? (
        <div className="space-y-4">
          {isLoadingTree ? (
            <p className="text-sm text-slate-500 dark:text-slate-400">{tCommon('loading')}</p>
          ) : null}

          {!isLoadingTree && tree.length === 0 ? (
            <p className="text-sm text-slate-500 dark:text-slate-400">{t('noVenuesForOrg')}</p>
          ) : null}

          {tree.length > 0 ? (
            <div className="divide-y divide-slate-100 dark:divide-slate-800 rounded-lg border border-slate-200 dark:border-slate-700">
            {tree.map((venue) => (
              <div key={venue.id} className="p-3 space-y-2">
                <div className={`flex flex-wrap items-start justify-between gap-2 ${rowHoverClass}`}>
                  <div className="min-w-0">
                    <p className="font-medium text-slate-900 dark:text-white">{venue.name}</p>
                    {venue.address ? (
                      <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                        {venue.address}
                      </p>
                    ) : null}
                  </div>
                  {rowActions(
                    () => openVenueModal('edit', venue),
                    () =>
                      setDeleteTarget({
                        kind: 'venue',
                        id: venue.id,
                        name: venue.name,
                      }),
                    <Button
                      type="button"
                      size="sm"
                      variant="secondary"
                      onClick={() => openRoomModal('add', venue.id)}
                    >
                      {t('addRoom')}
                    </Button>
                  )}
                </div>

                {venue.rooms.length === 0 ? (
                  <p className="text-xs text-slate-500 dark:text-slate-400 pl-2">
                    {t('noRoomsInVenue')}
                  </p>
                ) : null}

                {venue.rooms.map((room) => (
                  <div
                    key={room.id}
                    className="ml-3 pl-3 border-l-2 border-slate-200 dark:border-slate-700 space-y-2"
                  >
                    <div className={`flex flex-wrap items-center justify-between gap-2 ${rowHoverClass}`}>
                      <p className="text-sm font-medium text-slate-800 dark:text-slate-200">
                        {room.name}
                      </p>
                      {rowActions(
                        () => openRoomModal('edit', venue.id, room),
                        () =>
                          setDeleteTarget({
                            kind: 'room',
                            id: room.id,
                            name: room.name,
                          }),
                        <Button
                          type="button"
                          size="sm"
                          variant="secondary"
                          onClick={() => openTableModal('add', room.id)}
                        >
                          {t('addTable')}
                        </Button>
                      )}
                    </div>

                    {room.tables.length === 0 ? (
                      <p className="text-xs text-slate-500 dark:text-slate-400 pl-1">
                        {t('noTablesInRoom')}
                      </p>
                    ) : (
                      <ul className="space-y-1 pl-1">
                        {room.tables.map((table) => (
                          <li
                            key={table.id}
                            className={`flex flex-wrap items-center justify-between gap-2 text-sm text-slate-600 dark:text-slate-300 ${rowHoverClass}`}
                          >
                            <span>
                              {table.label}
                              <span className="text-xs text-slate-500 ml-2">
                                {t('maxPlayers')}: {table.max_players}
                              </span>
                            </span>
                            {rowActions(
                              () => openTableModal('edit', room.id, table),
                              () =>
                                setDeleteTarget({
                                  kind: 'table',
                                  id: table.id,
                                  label: table.label,
                                })
                            )}
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                ))}
              </div>
            ))}
            </div>
          ) : null}
        </div>
      ) : null}

      <Modal
        isOpen={venueModalOpen}
        onClose={closeEntityModal}
        title={entityModal?.kind === 'venue' && entityModal.mode === 'edit' ? t('editVenue') : t('addVenue')}
        footer={modalFooter(submitVenue, !!venueName.trim())}
      >
        <div className="space-y-3">
          <Input
            label={t('venue')}
            value={venueName}
            onChange={(e) => setVenueName(e.target.value)}
            placeholder="Community hall"
          />
          <Input
            label={t('address')}
            value={venueAddress}
            onChange={(e) => setVenueAddress(e.target.value)}
          />
        </div>
      </Modal>

      <Modal
        isOpen={roomModalOpen}
        onClose={closeEntityModal}
        title={entityModal?.kind === 'room' && entityModal.mode === 'edit' ? t('editRoom') : t('addRoom')}
        footer={modalFooter(submitRoom, !!roomName.trim())}
      >
        <Input label={t('room')} value={roomName} onChange={(e) => setRoomName(e.target.value)} />
      </Modal>

      <Modal
        isOpen={tableModalOpen}
        onClose={closeEntityModal}
        title={entityModal?.kind === 'table' && entityModal.mode === 'edit' ? t('editTable') : t('addTable')}
        footer={modalFooter(submitTable, !!tableLabel.trim())}
      >
        <div className="space-y-3">
          <Input label={t('table')} value={tableLabel} onChange={(e) => setTableLabel(e.target.value)} />
          <Input
            label={t('maxPlayers')}
            type="number"
            min={1}
            max={20}
            value={tableMaxPlayers}
            onChange={(e) => setTableMaxPlayers(e.target.value)}
          />
        </div>
      </Modal>

      <ConfirmDialog
        isOpen={deleteTarget !== null}
        onClose={() => setDeleteTarget(null)}
        onConfirm={() => void confirmDelete()}
        title={deleteTitle}
        message={
          <div className="space-y-2">
            <p>{deleteMessage}</p>
            <p className="text-sm text-slate-500 dark:text-slate-400">
              {t('venueDeleteCascadeNote')}
            </p>
          </div>
        }
        confirmLabel={t('remove')}
        cancelLabel={tCommon('cancel')}
        variant="danger"
        isLoading={isSubmitting}
      />
    </div>
  );
}