'use client';

import { FormEvent, useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { Link } from '@/i18n/routing';
import { Button, Card, Checkbox, Input, Select } from '@/components/ui';
import {
  DiscordWebhook,
  messagingApi,
  MessageSchedule,
  MessageScheduleUpdate,
  WhatsAppGroupCandidate,
} from '@/lib/api/endpoints/messaging';
import { apiErrorMessage } from '@/lib/api/client';
import { whatsAppGroupOptions } from '@/lib/whatsappGroups';

interface MessageScheduleFormProps {
  organizationId: string;
  messageType: string;
}

const CHANNEL_OPTIONS = ['DISCORD', 'WHATSAPP', 'TELEGRAM'] as const;

const CHANNEL_LABEL_KEYS: Record<(typeof CHANNEL_OPTIONS)[number], 'channelDiscord' | 'channelWhatsapp' | 'channelTelegram'> = {
  DISCORD: 'channelDiscord',
  WHATSAPP: 'channelWhatsapp',
  TELEGRAM: 'channelTelegram',
};

const WEEKDAY_KEYS = [
  'weekdayMonday',
  'weekdayTuesday',
  'weekdayWednesday',
  'weekdayThursday',
  'weekdayFriday',
  'weekdaySaturday',
  'weekdaySunday',
] as const;

export function MessageScheduleForm({ organizationId, messageType }: MessageScheduleFormProps) {
  const t = useTranslations('Messaging');
  const [schedule, setSchedule] = useState<MessageSchedule | null>(null);
  const [webhooks, setWebhooks] = useState<DiscordWebhook[]>([]);
  const [waGroups, setWaGroups] = useState<WhatsAppGroupCandidate[]>([]);
  const [waUnavailable, setWaUnavailable] = useState(false);
  const [langEn, setLangEn] = useState(true);
  const [langNl, setLangNl] = useState(false);
  const [sendTime, setSendTime] = useState('15:00');
  const [cadence, setCadence] = useState('daily');
  const [sendWeekday, setSendWeekday] = useState('0');
  const [scheduleEnabled, setScheduleEnabled] = useState(true);
  const [channels, setChannels] = useState<string[]>(['DISCORD', 'WHATSAPP']);
  const [discordWebhookId, setDiscordWebhookId] = useState('');
  const [whatsappGroupJid, setWhatsappGroupJid] = useState('');
  const [telegramChatId, setTelegramChatId] = useState('');
  const [tgChats, setTgChats] = useState<{ id: string; label: string; chat_id: string }[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    async function load() {
      setLoading(true);
      const [msgRes, hooksRes, groupsRes, tgRes] = await Promise.all([
        messagingApi.getMessage(organizationId, messageType),
        messagingApi.listDiscordWebhooks(organizationId),
        messagingApi.listWhatsAppGroups(organizationId),
        messagingApi.listTelegramChats(organizationId),
      ]);
      if (msgRes.error) {
        setError(apiErrorMessage(msgRes.error));
      } else if (msgRes.data) {
        applySchedule(msgRes.data);
      }
      if (hooksRes.data) {
        setWebhooks(hooksRes.data);
      }
      setWaUnavailable(Boolean(groupsRes.error));
      if (groupsRes.data) {
        const list = [...groupsRes.data.candidates];
        if (groupsRes.data.auto_selected) {
          list.unshift(groupsRes.data.auto_selected);
        }
        const seen = new Set<string>();
        setWaGroups(
          list.filter((g) => {
            if (seen.has(g.jid)) return false;
            seen.add(g.jid);
            return true;
          })
        );
      }
      if (tgRes.data) {
        setTgChats(tgRes.data);
      }
      setLoading(false);
    }
    void load();
  }, [organizationId, messageType]);

  const applySchedule = (data: MessageSchedule) => {
    setSchedule(data);
    setLangEn(data.languages.includes('en'));
    setLangNl(data.languages.includes('nl'));
    setSendTime(data.local_send_time.slice(0, 5));
    setCadence(data.cadence);
    setSendWeekday(String(data.send_weekday ?? 0));
    setScheduleEnabled(data.enabled);
    setChannels(data.channels.length ? data.channels : ['DISCORD', 'WHATSAPP']);
    setDiscordWebhookId(data.discord_webhook_id ?? '');
    setWhatsappGroupJid(data.whatsapp_group_jid ?? '');
    setTelegramChatId(data.telegram_chat_id ?? '');
  };

  const toggleChannel = (channel: string) => {
    setChannels((prev) =>
      prev.includes(channel) ? prev.filter((c) => c !== channel) : [...prev, channel]
    );
  };

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setError(null);
    setSaved(false);
    const languages: string[] = [];
    if (langEn) languages.push('en');
    if (langNl) languages.push('nl');
    const payload: MessageScheduleUpdate = {
      enabled: scheduleEnabled,
      local_send_time: `${sendTime}:00`,
      channels,
      languages,
      discord_webhook_id: channels.includes('DISCORD')
        ? discordWebhookId || null
        : null,
      whatsapp_group_jid: channels.includes('WHATSAPP')
        ? whatsappGroupJid || null
        : null,
      telegram_chat_id: channels.includes('TELEGRAM')
        ? telegramChatId || null
        : null,
    };
    if (schedule?.cadence_configurable) {
      payload.cadence = cadence;
      if (cadence === 'weekly') {
        payload.send_weekday = Number(sendWeekday);
      } else {
        payload.send_weekday = null;
      }
    }
    const res = await messagingApi.updateMessage(organizationId, messageType, payload);
    if (res.error) {
      setError(apiErrorMessage(res.error));
    } else if (res.data) {
      applySchedule(res.data);
      setSaved(true);
    }
    setSaving(false);
  };

  if (loading) {
    return <p className="text-sm text-slate-600 dark:text-slate-300">{t('loading')}</p>;
  }

  const webhookOptions = webhooks.map((w) => ({ value: w.id, label: w.label }));
  const groupOptions = whatsAppGroupOptions(waGroups, (parts) => t('duplicateGroup', parts));
  const savedJid = schedule?.whatsapp_group_jid;
  if (savedJid && !waGroups.some((g) => g.jid === savedJid)) {
    // The list comes from the live session, so keep the stored choice visible without it.
    groupOptions.push({
      value: savedJid,
      label: t('savedGroup', {
        name: schedule.whatsapp_group_name || savedJid,
        id: savedJid.split('@')[0].slice(-4),
      }),
    });
  }
  const telegramOptions = tgChats.map((c) => ({
    value: c.id,
    label: `${c.label} (${c.chat_id})`,
  }));
  const weekdayOptions = WEEKDAY_KEYS.map((key, index) => ({
    value: String(index),
    label: t(key),
  }));
  const cadenceOptions = [
    { value: 'daily', label: t('cadenceDaily') },
    { value: 'weekly', label: t('cadenceWeekly') },
  ];
  const isDayBefore = schedule?.schedule_kind === 'DAY_BEFORE';

  return (
    <Card className="p-4">
      <form onSubmit={(e) => void onSubmit(e)} className="space-y-4">
        <h2 className="text-lg font-semibold text-slate-900 dark:text-white">
          {t('scheduleTitle')}
        </h2>

        {isDayBefore ? (
          <p className="text-sm text-slate-600 dark:text-slate-300">{t('dayBeforeHint')}</p>
        ) : null}

        <div className="flex flex-col gap-2">
          <p className="text-sm font-medium text-slate-700 dark:text-slate-200">{t('channels')}</p>
          {CHANNEL_OPTIONS.map((channel) => (
            <Checkbox
              key={channel}
              checked={channels.includes(channel)}
              onChange={() => toggleChannel(channel)}
              label={t(CHANNEL_LABEL_KEYS[channel])}
            />
          ))}
          <p className="text-xs text-slate-500">
            <Link href="/admin/messaging/channels" className="underline">
              {t('channelsLink')}
            </Link>
          </p>
        </div>

        {channels.includes('DISCORD') ? (
          <Select
            label={t('discordWebhookTarget')}
            value={discordWebhookId}
            onChange={(e) => setDiscordWebhookId(e.target.value)}
            options={webhookOptions}
            placeholder={t('chooseDiscordWebhook')}
          />
        ) : null}

        {channels.includes('WHATSAPP') ? (
          <Select
            name="whatsappGroup"
            label={t('whatsappGroupTarget')}
            value={whatsappGroupJid}
            onChange={(e) => setWhatsappGroupJid(e.target.value)}
            options={groupOptions}
            placeholder={t('chooseWhatsappGroup')}
            helperText={waUnavailable ? t('whatsappDisconnected') : undefined}
          />
        ) : null}

        {channels.includes('TELEGRAM') ? (
          <Select
            label={t('telegramChatTarget')}
            value={telegramChatId}
            onChange={(e) => setTelegramChatId(e.target.value)}
            options={telegramOptions}
            placeholder={t('chooseTelegramChat')}
          />
        ) : null}

        <div className="flex flex-col gap-2">
          <Checkbox checked={langEn} onChange={(e) => setLangEn(e.target.checked)} label={t('languageEn')} />
          <Checkbox checked={langNl} onChange={(e) => setLangNl(e.target.checked)} label={t('languageNl')} />
        </div>

        {schedule?.cadence_configurable ? (
          <div className="space-y-3">
            <Select
              label={t('cadence')}
              value={cadence}
              onChange={(e) => setCadence(e.target.value)}
              options={cadenceOptions}
            />
            {cadence === 'weekly' ? (
              <Select
                label={t('sendWeekday')}
                value={sendWeekday}
                onChange={(e) => setSendWeekday(e.target.value)}
                options={weekdayOptions}
              />
            ) : null}
          </div>
        ) : null}

        <div className="space-y-1">
          <label className="text-sm font-medium text-slate-700 dark:text-slate-200">{t('sendTime')}</label>
          <div className="flex items-center gap-2 flex-wrap">
            <Input type="time" value={sendTime} onChange={(e) => setSendTime(e.target.value)} aria-label={t('sendTime')} />
            <span className="text-sm text-slate-500 dark:text-slate-400">
              {t('timezoneLabel', { timezone: schedule?.timezone ?? 'Europe/Amsterdam' })}
            </span>
          </div>
        </div>

        <Checkbox
          checked={scheduleEnabled}
          onChange={(e) => setScheduleEnabled(e.target.checked)}
          label={t('scheduleEnabled')}
        />

        {error ? (
          <p className="text-sm text-red-600 dark:text-red-400" role="alert">
            {error}
          </p>
        ) : null}
        {saved ? <p className="text-sm text-green-700 dark:text-green-400">{t('saved')}</p> : null}

        <Button type="submit" variant="primary" disabled={saving}>
          {saving ? t('saving') : t('save')}
        </Button>
      </form>
    </Card>
  );
}