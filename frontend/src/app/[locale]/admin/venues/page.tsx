'use client';

import { useEffect, useId, useState } from 'react';
import { useTranslations } from 'next-intl';
import { Button, Input, Card, Select, Modal } from '@/components/ui';
import { useAdminOrgScope } from '@/hooks/useAdminOrgScope';
import { AdminPageHeader } from '@/components/admin/AdminPageHeader';
import { OrgScopeEmptyState } from '@/components/admin/OrgScopeEmptyState';
import { useToast } from '@/contexts/ToastContext';
import { nightsApi, OrganizationSummary, Venue, Room, RoomTable } from '@/lib/api';

type AddModal = 'venue' | 'room' | 'table' | null;

export default function AdminVenuesPage() {
  const t = useTranslations('Nights');
  const tCommon = useTranslations('Common');
  const { lockedOrgId, showOrgPicker } = useAdminOrgScope();
  const { showError } = useToast();
  const venueSelectLabelId = useId();
  const roomSelectLabelId = useId();
  const [, setOrganizations] = useState<OrganizationSummary[]>([]);
  const [organizationId, setOrganizationId] = useState('');
  const [venues, setVenues] = useState<Venue[]>([]);
  const [venueId, setVenueId] = useState('');
  const [rooms, setRooms] = useState<Room[]>([]);
  const [roomId, setRoomId] = useState('');
  const [tables, setTables] = useState<RoomTable[]>([]);

  const [addModal, setAddModal] = useState<AddModal>(null);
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

  useEffect(() => {
    if (!organizationId) return;
    nightsApi.listVenues(organizationId).then((r) => r.data && setVenues(r.data));
  }, [organizationId]);

  useEffect(() => {
    if (venues.length === 1 && !venueId) setVenueId(venues[0].id);
  }, [venues, venueId]);

  useEffect(() => {
    if (!venueId) return;
    nightsApi.listRooms(venueId).then((r) => r.data && setRooms(r.data));
  }, [venueId]);

  useEffect(() => {
    if (rooms.length === 1 && !roomId) setRoomId(rooms[0].id);
  }, [rooms, roomId]);

  useEffect(() => {
    if (!roomId) return;
    nightsApi.listRoomTables(roomId).then((r) => r.data && setTables(r.data));
  }, [roomId]);

  const closeModal = () => {
    setAddModal(null);
    setVenueName('');
    setVenueAddress('');
    setRoomName('');
    setTableLabel('');
    setTableMaxPlayers('6');
  };

  const submitVenue = async () => {
    if (!organizationId || !venueName.trim()) return;
    setIsSubmitting(true);
    const res = await nightsApi.createVenue({
      organization_id: organizationId,
      name: venueName.trim(),
      address: venueAddress.trim() || undefined,
    });
    setIsSubmitting(false);
    if (res.error) {
      showError(res.error.message);
      return;
    }
    if (res.data) setVenueId(res.data.id);
    const list = await nightsApi.listVenues(organizationId);
    if (list.data) setVenues(list.data);
    closeModal();
  };

  const submitRoom = async () => {
    if (!venueId || !roomName.trim()) return;
    setIsSubmitting(true);
    const res = await nightsApi.createRoom({ venue_id: venueId, name: roomName.trim() });
    setIsSubmitting(false);
    if (res.error) {
      showError(res.error.message);
      return;
    }
    if (res.data) setRoomId(res.data.id);
    const list = await nightsApi.listRooms(venueId);
    if (list.data) setRooms(list.data);
    closeModal();
  };

  const submitTable = async () => {
    if (!roomId || !tableLabel.trim()) return;
    setIsSubmitting(true);
    const res = await nightsApi.createRoomTable({
      room_id: roomId,
      label: tableLabel.trim(),
      max_players: Number(tableMaxPlayers) || 6,
    });
    setIsSubmitting(false);
    if (res.error) {
      showError(res.error.message);
      return;
    }
    const list = await nightsApi.listRoomTables(roomId);
    if (list.data) setTables(list.data);
    closeModal();
  };

  const modalFooter = (onSave: () => void, canSave: boolean) => (
    <div className="flex justify-end gap-3">
      <Button type="button" variant="ghost" onClick={closeModal} disabled={isSubmitting}>
        {tCommon('cancel')}
      </Button>
      <Button type="button" onClick={onSave} disabled={!canSave || isSubmitting} isLoading={isSubmitting}>
        {tCommon('save')}
      </Button>
    </div>
  );

  return (
    <div className="space-y-6">
      <AdminPageHeader title={t('venuePath')} />

      {showOrgPicker && !organizationId ? <OrgScopeEmptyState /> : null}

      {organizationId && (
        <Card className="p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3
              id={venueSelectLabelId}
              className="font-medium text-slate-900 dark:text-white"
            >
              {t('venue')}
            </h3>
            <Button size="sm" onClick={() => setAddModal('venue')}>
              {t('addVenue')}
            </Button>
          </div>
          <Select
            value={venueId}
            onChange={(e) => {
              setVenueId(e.target.value);
              setRoomId('');
            }}
            options={venues.map((v) => ({ value: v.id, label: v.name }))}
            placeholder="—"
            aria-labelledby={venueSelectLabelId}
          />
        </Card>
      )}

      {venueId && (
        <Card className="p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3
              id={roomSelectLabelId}
              className="font-medium text-slate-900 dark:text-white"
            >
              {t('room')}
            </h3>
            <Button size="sm" onClick={() => setAddModal('room')}>
              {t('addRoom')}
            </Button>
          </div>
          <Select
            value={roomId}
            onChange={(e) => setRoomId(e.target.value)}
            options={rooms.map((r) => ({ value: r.id, label: r.name }))}
            placeholder="—"
            aria-labelledby={roomSelectLabelId}
          />
        </Card>
      )}

      {roomId && (
        <Card className="p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="font-medium text-slate-900 dark:text-white">{t('table')}</h3>
            <Button size="sm" onClick={() => setAddModal('table')}>
              {t('addTable')}
            </Button>
          </div>
          <ul className="text-sm text-slate-600 dark:text-slate-300 space-y-1">
            {tables.map((tb) => (
              <li key={tb.id} className="flex flex-wrap items-center gap-2 justify-between">
                <span>{tb.label}</span>
                <span className="text-xs text-slate-500">
                  {t('maxPlayers')}: {tb.max_players}
                </span>
              </li>
            ))}
          </ul>
        </Card>
      )}

      <Modal
        isOpen={addModal === 'venue'}
        onClose={closeModal}
        title={t('addVenue')}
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
        isOpen={addModal === 'room'}
        onClose={closeModal}
        title={t('addRoom')}
        footer={modalFooter(submitRoom, !!roomName.trim())}
      >
        <Input label={t('room')} value={roomName} onChange={(e) => setRoomName(e.target.value)} />
      </Modal>

      <Modal
        isOpen={addModal === 'table'}
        onClose={closeModal}
        title={t('addTable')}
        footer={modalFooter(submitTable, !!tableLabel.trim())}
      >
        <Input label={t('table')} value={tableLabel} onChange={(e) => setTableLabel(e.target.value)} />
        <Input
          label={t('maxPlayers')}
          type="number"
          min={1}
          max={20}
          value={tableMaxPlayers}
          onChange={(e) => setTableMaxPlayers(e.target.value)}
        />
      </Modal>
    </div>
  );
}