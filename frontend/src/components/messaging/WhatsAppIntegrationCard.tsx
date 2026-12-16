'use client';

import { FormEvent, useCallback, useEffect, useRef, useState } from 'react';
import { useTranslations } from 'next-intl';
import { useAuth } from '@/contexts/AuthContext';
import { Badge, Button, Card, Checkbox, Input, Select } from '@/components/ui';
import {
  messagingApi,
  WhatsAppGroupCandidate,
  WhatsAppIntegration,
  WhatsAppLinkStatus,
} from '@/lib/api/endpoints/messaging';
import { apiErrorMessage } from '@/lib/api/client';
import { whatsAppGroupOptions } from '@/lib/whatsappGroups';
import { scheduleScrollToFirstFieldError } from '@/lib/forms/scrollToFirstFieldError';
import { useScrollToFieldErrors } from '@/lib/forms/useScrollToFieldErrors';

interface WhatsAppIntegrationCardProps {
  organizationId: string;
}

export function WhatsAppIntegrationCard({ organizationId }: WhatsAppIntegrationCardProps) {
  const t = useTranslations('Messaging.whatsapp');
  const tMessaging = useTranslations('Messaging');
  const { user, orgMemberships } = useAuth();
  const isOrgAdminMember = orgMemberships.some(
    (m) => m.organization_id === organizationId && m.role === 'ADMIN'
  );
  const linkingRestricted =
    user?.global_role === 'SUPER_ADMIN' && !isOrgAdminMember;
  const [integration, setIntegration] = useState<WhatsAppIntegration | null>(null);
  const [linkStatus, setLinkStatus] = useState<WhatsAppLinkStatus | null>(null);
  const [disclosureChecked, setDisclosureChecked] = useState(false);
  const [linkMethod, setLinkMethod] = useState<'qr' | 'pairing'>('qr');
  const [phone, setPhone] = useState('');
  const [candidates, setCandidates] = useState<WhatsAppGroupCandidate[]>([]);
  const [selectedJid, setSelectedJid] = useState('');
  const [enabled, setEnabled] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [phoneError, setPhoneError] = useState<string | null>(null);
  const [testMessage, setTestMessage] = useState<string | null>(null);
  const [confirmUnlink, setConfirmUnlink] = useState(false);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    const res = await messagingApi.getWhatsAppIntegration(organizationId);
    if (res.error) {
      setError(apiErrorMessage(res.error));
      setIntegration(null);
    } else if (res.data) {
      setIntegration(res.data);
      setEnabled(res.data.enabled);
    }
    setLoading(false);
  }, [organizationId]);

  const loadGroups = useCallback(async () => {
    const res = await messagingApi.listWhatsAppGroups(organizationId);
    if (res.data) {
      if (res.data.auto_selected) {
        setSelectedJid(res.data.auto_selected.jid);
        await messagingApi.selectWhatsAppGroup(organizationId, {
          group_jid: res.data.auto_selected.jid,
          group_name: res.data.auto_selected.name,
          community_jid: res.data.auto_selected.linkedParent ?? undefined,
        });
        void load();
      } else {
        setCandidates(res.data.candidates);
      }
    }
  }, [organizationId, load]);

  useEffect(() => {
    void load();
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, [load]);

  useEffect(() => {
    if (integration?.ui_status === 'LINKED' && !integration.group_jid) {
      void loadGroups();
    }
  }, [integration?.ui_status, integration?.group_jid, loadGroups]);

  const pollLink = useCallback(() => {
    if (pollRef.current) clearInterval(pollRef.current);
    pollRef.current = setInterval(async () => {
      const res = await messagingApi.getWhatsAppLinkStatus(organizationId);
      if (res.data) {
        setLinkStatus(res.data);
        if (res.data.state === 'linked') {
          if (pollRef.current) clearInterval(pollRef.current);
          void load();
          void loadGroups();
        }
      }
    }, 2000);
  }, [organizationId, load, loadGroups]);

  const onAcknowledgeDisclosure = async () => {
    if (!disclosureChecked) return;
    setBusy(true);
    setError(null);
    const res = await messagingApi.acknowledgeWhatsAppDisclosure(organizationId);
    if (res.error) setError(apiErrorMessage(res.error));
    else if (res.data) setIntegration(res.data);
    setBusy(false);
  };

  useScrollToFieldErrors(phoneError);

  const startLink = useCallback(
    async (method: 'qr' | 'pairing', pairingPhone?: string) => {
      if (method === 'pairing' && !pairingPhone?.trim()) {
        setPhoneError(t('phoneRequired'));
        scheduleScrollToFirstFieldError();
        return;
      }
      setBusy(true);
      setError(null);
      setPhoneError(null);
      setLinkStatus(null);
      const res = await messagingApi.startWhatsAppLink(organizationId, {
        method,
        phone: method === 'pairing' ? pairingPhone!.trim() : undefined,
      });
      if (res.error) {
        setError(apiErrorMessage(res.error));
      } else if (res.data) {
        setLinkStatus(res.data);
        if (res.data.error) {
          setError(res.data.error);
        }
        if (res.data.state === 'linking' || res.data.qr || res.data.pairing_code) {
          pollLink();
        }
      }
      setBusy(false);
    },
    [organizationId, pollLink, t]
  );

  const onQrTab = () => {
    setLinkMethod('qr');
    void startLink('qr');
  };

  const onStartLink = async (event: FormEvent) => {
    event.preventDefault();
    if (linkMethod === 'qr') {
      void startLink('qr');
    } else {
      void startLink('pairing', phone);
    }
  };

  const onSelectGroup = async () => {
    if (!selectedJid) return;
    const candidate = candidates.find((c) => c.jid === selectedJid);
    setBusy(true);
    setError(null);
    const res = await messagingApi.selectWhatsAppGroup(organizationId, {
      group_jid: selectedJid,
      group_name: candidate?.name,
      community_jid: candidate?.linkedParent ?? undefined,
    });
    if (res.error) setError(apiErrorMessage(res.error));
    else if (res.data) {
      setIntegration(res.data);
      setCandidates([]);
    }
    setBusy(false);
  };

  const onSaveEnabled = async () => {
    setBusy(true);
    setError(null);
    const res = await messagingApi.updateWhatsAppIntegration(organizationId, { enabled });
    if (res.error) setError(apiErrorMessage(res.error));
    else if (res.data) setIntegration(res.data);
    setBusy(false);
  };

  const onTest = async () => {
    setBusy(true);
    setTestMessage(null);
    setError(null);
    const res = await messagingApi.testWhatsAppIntegration(organizationId);
    if (res.error) setError(apiErrorMessage(res.error));
    else if (res.data) {
      setTestMessage(res.data.ok ? t('testSuccess') : res.data.error ?? t('testFailed'));
      if (res.data.ok) void load();
    }
    setBusy(false);
  };

  const onUnlink = async () => {
    if (!confirmUnlink) {
      setConfirmUnlink(true);
      return;
    }
    setBusy(true);
    setError(null);
    const res = await messagingApi.unlinkWhatsAppIntegration(organizationId);
    if (res.error) setError(apiErrorMessage(res.error));
    else if (res.data) {
      setIntegration(res.data);
      setLinkStatus(null);
      setCandidates([]);
      setConfirmUnlink(false);
    }
    setBusy(false);
  };

  if (loading) {
    return <p className="text-sm text-slate-600 dark:text-slate-300">{t('loading')}</p>;
  }

  const uiStatus = integration?.ui_status ?? 'NOT_CONFIGURED';
  const disclosureDone = integration?.disclosure_acknowledged ?? false;
  const linked = uiStatus === 'LINKED' || uiStatus === 'OPTED_OUT' || Boolean(integration?.phone_number);

  return (
    <Card className="p-4 space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="text-lg font-semibold text-slate-900 dark:text-white">{t('title')}</h2>
        <Badge variant={uiStatus === 'LINKED' ? 'success' : uiStatus === 'NEEDS_ATTENTION' ? 'danger' : 'secondary'}>
          {t(`status.${uiStatus}`)}
        </Badge>
      </div>
      <p className="text-sm text-slate-600 dark:text-slate-300">{t('description')}</p>
      {error ? <p className="text-sm text-red-600">{error}</p> : null}
      {linkStatus?.error && !error ? (
        <p className="text-sm text-red-600">{linkStatus.error}</p>
      ) : null}

      {!disclosureDone ? (
        <div className="space-y-3 border rounded-md p-3">
          <p className="text-sm whitespace-pre-wrap">{t('disclosureText')}</p>
          <Checkbox
            name="whatsappDisclosure"
            checked={disclosureChecked}
            onChange={(e) => setDisclosureChecked(e.target.checked)}
            label={t('disclosureCheckbox')}
          />
          <Button type="button" disabled={!disclosureChecked || busy} onClick={() => void onAcknowledgeDisclosure()}>
            {t('acknowledge')}
          </Button>
        </div>
      ) : null}

      {disclosureDone && !linked && linkingRestricted ? (
        <p className="text-sm text-slate-600 dark:text-slate-300">{t('phoneAccessRequired')}</p>
      ) : null}

      {disclosureDone && !linked && !linkingRestricted ? (
        <form onSubmit={onStartLink} className="space-y-3">
          <div className="flex gap-2">
            <Button
              type="button"
              variant={linkMethod === 'qr' ? 'primary' : 'secondary'}
              disabled={busy}
              isLoading={busy && linkMethod === 'qr'}
              onClick={onQrTab}
            >
              {t('tabQr')}
            </Button>
            <Button
              type="button"
              variant={linkMethod === 'pairing' ? 'primary' : 'secondary'}
              disabled={busy}
              onClick={() => setLinkMethod('pairing')}
            >
              {t('tabPairing')}
            </Button>
          </div>
          {linkMethod === 'pairing' ? (
            <Input
              name="whatsappPairingPhone"
              value={phone}
              error={phoneError ?? undefined}
              onChange={(e) => {
                setPhoneError(null);
                setPhone(e.target.value);
              }}
              placeholder={t('phonePlaceholder')}
            />
          ) : null}
          {linkMethod === 'pairing' ? (
            <Button type="submit" disabled={busy} isLoading={busy}>
              {t('startLink')}
            </Button>
          ) : null}
          {linkStatus?.state === 'linking' && !linkStatus.qr && !linkStatus.pairing_code ? (
            <p className="text-sm text-slate-600 dark:text-slate-300">{t('linkWaiting')}</p>
          ) : null}
          {linkStatus?.qr ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={linkStatus.qr} alt={t('qrAlt')} className="max-w-xs border rounded" />
          ) : null}
          {linkStatus?.pairing_code ? (
            <p className="font-mono text-lg">{linkStatus.pairing_code}</p>
          ) : null}
        </form>
      ) : null}

      {linked && candidates.length > 0 ? (
        <div className="space-y-2">
          <Select
            value={selectedJid}
            onChange={(e) => setSelectedJid(e.target.value)}
            placeholder={t('chooseGroup')}
            options={whatsAppGroupOptions(candidates, (parts) =>
              tMessaging('duplicateGroup', parts)
            ).map((option, index) => ({
              ...option,
              label: candidates[index].selfIsAdmin
                ? option.label
                : `${option.label} ${t('notAdminSuffix')}`,
            }))}
          />
          <Button type="button" disabled={!selectedJid || busy} onClick={() => void onSelectGroup()}>
            {t('saveGroup')}
          </Button>
        </div>
      ) : null}

      {integration?.group_name ? (
        <p className="text-sm">{t('selectedGroup', { name: integration.group_name })}</p>
      ) : null}

      {linked && integration?.group_jid ? (
        <div className="space-y-3">
          <Checkbox
            name="whatsappEnabled"
            checked={enabled}
            onChange={(e) => setEnabled(e.target.checked)}
            label={t('enabled')}
          />
          <Button type="button" disabled={busy} onClick={() => void onSaveEnabled()}>
            {t('save')}
          </Button>
          <Button type="button" variant="secondary" disabled={busy} onClick={() => void onTest()}>
            {t('sendTest')}
          </Button>
          {testMessage ? <p className="text-sm">{testMessage}</p> : null}
          <Button type="button" variant="danger" disabled={busy} onClick={() => void onUnlink()}>
            {confirmUnlink ? t('confirmUnlink') : t('unlink')}
          </Button>
        </div>
      ) : null}
    </Card>
  );
}