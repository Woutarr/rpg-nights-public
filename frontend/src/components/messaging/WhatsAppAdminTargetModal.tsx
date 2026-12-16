'use client';

import { FormEvent, useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { whatsAppGroupOptions } from '@/lib/whatsappGroups';
import { Button, Input, Modal, Select } from '@/components/ui';
import {
  messagingAdminApi,
  WhatsAppAdminTargetUpdate,
} from '@/lib/api/endpoints/messaging_admin';
import {
  messagingApi,
  WhatsAppGroupCandidate,
} from '@/lib/api/endpoints/messaging';
import { apiErrorMessage } from '@/lib/api/client';

interface WhatsAppAdminTargetModalProps {
  organizationId: string;
  timezone: string;
  isOpen: boolean;
  onClose: () => void;
  onSaved: () => void;
}

export function WhatsAppAdminTargetModal({
  organizationId,
  timezone,
  isOpen,
  onClose,
  onSaved,
}: WhatsAppAdminTargetModalProps) {
  const t = useTranslations('Messaging.adminOverview');
  const tMessaging = useTranslations('Messaging');
  const [sendTime, setSendTime] = useState('15:00');
  const [groups, setGroups] = useState<WhatsAppGroupCandidate[]>([]);
  const [selectedJid, setSelectedJid] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen) return;
    void messagingApi.listWhatsAppGroups(organizationId).then((res) => {
      if (res.data) {
        const list = res.data.auto_selected
          ? [res.data.auto_selected, ...res.data.candidates]
          : res.data.candidates;
        setGroups(list);
      }
    });
    void messagingApi.listMessages(organizationId).then((res) => {
      const sendTime = res.data?.find((message) => message.local_send_time)?.local_send_time;
      if (sendTime) {
        setSendTime(sendTime.slice(0, 5));
      }
    });
  }, [isOpen, organizationId]);

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    const payload: WhatsAppAdminTargetUpdate = { local_send_time: `${sendTime}:00` };
    const candidate = groups.find((g) => g.jid === selectedJid);
    if (selectedJid) {
      payload.group_jid = selectedJid;
      payload.group_name = candidate?.name;
      payload.community_jid = candidate?.linkedParent ?? undefined;
    }
    const res = await messagingAdminApi.updateTarget(organizationId, payload);
    if (res.error) setError(apiErrorMessage(res.error));
    else {
      onSaved();
      onClose();
    }
    setBusy(false);
  };

  return (
    <Modal isOpen={isOpen} onClose={onClose} title={t('editTargetTitle')}>
      <form className="space-y-3" onSubmit={onSubmit}>
        <p className="text-sm text-slate-600">{t('timezoneLabel', { timezone })}</p>
        <Input
          type="time"
          value={sendTime}
          onChange={(e) => setSendTime(e.target.value)}
          label={t('sendTime')}
        />
        <Select
          value={selectedJid}
          onChange={(e) => setSelectedJid(e.target.value)}
          placeholder={t('chooseGroup')}
          options={whatsAppGroupOptions(groups, (parts) => tMessaging('duplicateGroup', parts))}
        />
        {error ? <p className="text-sm text-red-600">{error}</p> : null}
        <Button type="submit" disabled={busy}>
          {t('saveTarget')}
        </Button>
      </form>
    </Modal>
  );
}