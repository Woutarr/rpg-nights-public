'use client';

import { FormEvent, useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { Button, Card, Checkbox, Input } from '@/components/ui';
import {
  messagingApi,
  MessagingSettings,
  MessagingSettingsUpdate,
} from '@/lib/api/endpoints/messaging';

interface MessagingSettingsFormProps {
  organizationId: string;
}

export function MessagingSettingsForm({ organizationId }: MessagingSettingsFormProps) {
  const t = useTranslations('Messaging');
  const [settings, setSettings] = useState<MessagingSettings | null>(null);
  const [langEn, setLangEn] = useState(true);
  const [langNl, setLangNl] = useState(false);
  const [sendTime, setSendTime] = useState('15:00');
  const [scheduleEnabled, setScheduleEnabled] = useState(true);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    async function load() {
      setLoading(true);
      const res = await messagingApi.getSettings(organizationId);
      if (res.error) {
        setError(res.error);
      } else if (res.data) {
        setSettings(res.data);
        setLangEn(res.data.message_lang_en);
        setLangNl(res.data.message_lang_nl);
        setSendTime(res.data.local_send_time.slice(0, 5));
        setScheduleEnabled(res.data.schedule_enabled);
      }
      setLoading(false);
    }
    void load();
  }, [organizationId]);

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setError(null);
    setSaved(false);
    const payload: MessagingSettingsUpdate = {
      message_lang_en: langEn,
      message_lang_nl: langNl,
      local_send_time: `${sendTime}:00`,
      schedule_enabled: scheduleEnabled,
    };
    const res = await messagingApi.updateSettings(organizationId, payload);
    if (res.error) {
      setError(res.error);
    } else if (res.data) {
      setSettings(res.data);
      setSaved(true);
    }
    setSaving(false);
  };

  if (loading) {
    return <p className="text-sm text-slate-600 dark:text-slate-300">{t('loading')}</p>;
  }

  return (
    <Card className="p-4">
      <form onSubmit={(e) => void onSubmit(e)} className="space-y-4">
        <h2 className="text-lg font-semibold text-slate-900 dark:text-white">
          {t('settingsTitle')}
        </h2>
        <p className="text-sm text-slate-600 dark:text-slate-300">{t('settingsDescription')}</p>

        <div className="flex flex-col gap-2">
          <Checkbox
            checked={langEn}
            onChange={(e) => setLangEn(e.target.checked)}
            label={t('languageEn')}
          />
          <Checkbox
            checked={langNl}
            onChange={(e) => setLangNl(e.target.checked)}
            label={t('languageNl')}
          />
        </div>

        <div className="space-y-1">
          <label className="text-sm font-medium text-slate-700 dark:text-slate-200">
            {t('sendTime')}
          </label>
          <div className="flex items-center gap-2 flex-wrap">
            <Input
              type="time"
              value={sendTime}
              onChange={(e) => setSendTime(e.target.value)}
              aria-label={t('sendTime')}
            />
            <span className="text-sm text-slate-500 dark:text-slate-400">
              {t('timezoneLabel', { timezone: settings?.timezone ?? 'Europe/Amsterdam' })}
            </span>
          </div>
        </div>

        <Checkbox
          checked={scheduleEnabled}
          onChange={(e) => setScheduleEnabled(e.target.checked)}
          label={t('scheduleEnabled')}
        />

        {error && (
          <p className="text-sm text-red-600 dark:text-red-400" role="alert">
            {error}
          </p>
        )}
        {saved && (
          <p className="text-sm text-green-700 dark:text-green-400">{t('saved')}</p>
        )}

        <Button type="submit" variant="primary" disabled={saving}>
          {saving ? t('saving') : t('save')}
        </Button>
      </form>
    </Card>
  );
}