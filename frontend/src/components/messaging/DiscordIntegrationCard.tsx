'use client';

import { formatDateTime } from '@/lib/utils';
import { FormEvent, useCallback, useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { Badge, Button, Card, Checkbox, Input } from '@/components/ui';
import {
  DiscordIntegration,
  DiscordWebhook,
  messagingApi,
} from '@/lib/api/endpoints/messaging';
import { apiErrorMessage } from '@/lib/api/client';
import { scheduleScrollToFirstFieldError } from '@/lib/forms/scrollToFirstFieldError';
import { useScrollToFieldErrors } from '@/lib/forms/useScrollToFieldErrors';

const WEBHOOK_RE =
  /^https:\/\/(?:discord\.com|discordapp\.com|ptb\.discord\.com|canary\.discord\.com)\/api\/webhooks\/\d+\/[\w-]+$/;

interface DiscordIntegrationCardProps {
  organizationId: string;
}

export function DiscordIntegrationCard({ organizationId }: DiscordIntegrationCardProps) {
  const t = useTranslations('Messaging.discord');
  const [integration, setIntegration] = useState<DiscordIntegration | null>(null);
  const [webhooks, setWebhooks] = useState<DiscordWebhook[]>([]);
  const [newLabel, setNewLabel] = useState('');
  const [newUrl, setNewUrl] = useState('');
  const [testWebhookId, setTestWebhookId] = useState('');
  const [enabled, setEnabled] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [adding, setAdding] = useState(false);
  const [testing, setTesting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [webhookLabelError, setWebhookLabelError] = useState<string | null>(null);
  const [webhookUrlError, setWebhookUrlError] = useState<string | null>(null);
  const [testMessage, setTestMessage] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    const [intRes, hooksRes] = await Promise.all([
      messagingApi.getDiscordIntegration(organizationId),
      messagingApi.listDiscordWebhooks(organizationId),
    ]);
    if (intRes.error) {
      setError(apiErrorMessage(intRes.error));
      setIntegration(null);
    } else if (intRes.data) {
      setIntegration(intRes.data);
      setEnabled(intRes.data.enabled);
    }
    if (hooksRes.data) {
      setWebhooks(hooksRes.data);
      if (!testWebhookId && hooksRes.data[0]) {
        setTestWebhookId(hooksRes.data[0].id);
      }
    }
    setLoading(false);
  }, [organizationId]);

  useEffect(() => {
    void load();
  }, [load]);

  const onSaveEnabled = async (event: FormEvent) => {
    event.preventDefault();
    setSaved(false);
    setError(null);
    setSaving(true);
    const res = await messagingApi.updateDiscordIntegration(organizationId, { enabled });
    if (res.error) {
      setError(apiErrorMessage(res.error));
    } else if (res.data) {
      setIntegration(res.data);
      setEnabled(res.data.enabled);
      setSaved(true);
    }
    setSaving(false);
  };

  useScrollToFieldErrors({ webhookLabelError, webhookUrlError });

  const onAddWebhook = async () => {
    setWebhookLabelError(null);
    setWebhookUrlError(null);
    setError(null);
    const trimmedUrl = newUrl.trim();
    const trimmedLabel = newLabel.trim();
    if (!trimmedLabel) {
      setWebhookLabelError(t('labelRequired'));
      scheduleScrollToFirstFieldError();
      return;
    }
    if (!WEBHOOK_RE.test(trimmedUrl)) {
      setWebhookUrlError(t('invalidWebhook'));
      scheduleScrollToFirstFieldError();
      return;
    }
    setAdding(true);
    const res = await messagingApi.createDiscordWebhook(organizationId, {
      label: trimmedLabel,
      webhook_url: trimmedUrl,
    });
    if (res.error) {
      setError(apiErrorMessage(res.error));
    } else {
      setNewLabel('');
      setNewUrl('');
      await load();
    }
    setAdding(false);
  };

  const onRemoveWebhook = async (id: string) => {
    setSaving(true);
    setError(null);
    const res = await messagingApi.deleteDiscordWebhook(organizationId, id);
    if (res.error) {
      setError(apiErrorMessage(res.error));
    } else {
      await load();
    }
    setSaving(false);
  };

  const onTest = async () => {
    setTesting(true);
    setTestMessage(null);
    setError(null);
    const res = await messagingApi.testDiscordIntegration(
      organizationId,
      testWebhookId || undefined
    );
    if (res.error) {
      setError(apiErrorMessage(res.error));
    } else if (res.data) {
      setTestMessage(res.data.ok ? t('testSuccess') : res.data.error ?? t('testFailed'));
      if (res.data.ok) {
        void load();
      }
    }
    setTesting(false);
  };

  if (loading) {
    return <p className="text-sm text-slate-600 dark:text-slate-300">{t('loading')}</p>;
  }

  const hasWebhook = (integration?.webhook_count ?? webhooks.length) > 0;
  const statusKey = integration?.status ?? 'NOT_CONNECTED';

  return (
    <Card className="p-4 space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="text-lg font-semibold text-slate-900 dark:text-white">
          {t('title')}
        </h2>
        <Badge variant={statusKey === 'CONNECTED' ? 'success' : statusKey === 'ERROR' ? 'danger' : 'secondary'}>
          {t(`status.${statusKey}`)}
        </Badge>
      </div>
      <p className="text-sm text-slate-600 dark:text-slate-300">{t('description')}</p>

      <div className="space-y-2">
        <p className="text-sm font-medium text-slate-700 dark:text-slate-200">{t('webhooksList')}</p>
        {webhooks.length === 0 ? (
          <p className="text-sm text-slate-500">{t('noWebhooks')}</p>
        ) : (
          <ul className="space-y-2">
            {webhooks.map((hook) => (
              <li
                key={hook.id}
                className="flex flex-wrap items-center gap-2 rounded border border-slate-200 dark:border-slate-700 px-3 py-2 text-sm"
              >
                <span className="font-medium">{hook.label}</span>
                {hook.masked_url ? (
                  <span className="font-mono text-xs text-slate-500">{hook.masked_url}</span>
                ) : null}
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  disabled={saving}
                  onClick={() => void onRemoveWebhook(hook.id)}
                >
                  {t('removeWebhook')}
                </Button>
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="space-y-2 rounded-lg border border-dashed border-slate-300 dark:border-slate-600 p-3">
        <p className="text-sm font-medium">{t('addWebhook')}</p>
        <Input
          name="discordWebhookLabel"
          value={newLabel}
          error={webhookLabelError ?? undefined}
          onChange={(e) => {
            setWebhookLabelError(null);
            setNewLabel(e.target.value);
          }}
          placeholder={t('webhookLabelName')}
          aria-label={t('webhookLabelName')}
        />
        <Input
          type="url"
          name="discordWebhookUrl"
          value={newUrl}
          error={webhookUrlError ?? undefined}
          onChange={(e) => {
            setWebhookUrlError(null);
            setNewUrl(e.target.value);
          }}
          placeholder={t('webhookPlaceholder')}
          aria-label={t('webhookLabel')}
        />
        <Button type="button" variant="secondary" size="sm" disabled={adding} onClick={() => void onAddWebhook()}>
          {adding ? t('saving') : t('addWebhookButton')}
        </Button>
      </div>

      <form onSubmit={(e) => void onSaveEnabled(e)} className="space-y-3">
        <Checkbox
          name="discordEnabled"
          checked={enabled}
          onChange={(e) => setEnabled(e.target.checked)}
          label={t('enabled')}
          disabled={!hasWebhook}
        />
        {error && <p className="text-sm text-red-600 dark:text-red-400">{error}</p>}
        {saved && <p className="text-sm text-green-700 dark:text-green-400">{t('saved')}</p>}
        <div className="flex flex-wrap gap-2 items-center">
          <Button type="submit" variant="primary" disabled={saving}>
            {saving ? t('saving') : t('save')}
          </Button>
          {hasWebhook ? (
            <>
              <select
                className="rounded border border-slate-300 dark:border-slate-600 bg-transparent px-2 py-1 text-sm"
                value={testWebhookId}
                onChange={(e) => setTestWebhookId(e.target.value)}
                aria-label={t('testWebhookSelect')}
              >
                {webhooks.map((hook) => (
                  <option key={hook.id} value={hook.id}>
                    {hook.label}
                  </option>
                ))}
              </select>
              <Button
                type="button"
                variant="secondary"
                disabled={testing || !testWebhookId}
                onClick={() => void onTest()}
              >
                {testing ? t('testing') : t('sendTest')}
              </Button>
            </>
          ) : null}
        </div>
      </form>

      {testMessage && (
        <p
          className={`text-sm ${testMessage === t('testSuccess') ? 'text-green-700 dark:text-green-400' : 'text-red-600 dark:text-red-400'}`}
        >
          {testMessage}
        </p>
      )}

      {integration?.last_success_at && (
        <p className="text-xs text-slate-500 dark:text-slate-400">
          {t('lastSuccess', { time: formatDateTime(integration.last_success_at) })}
        </p>
      )}
      {integration?.last_error && (
        <p className="text-xs text-red-600 dark:text-red-400">
          {t('lastError', {
            time: integration.last_error_at
              ? formatDateTime(integration.last_error_at)
              : '—',
            message: integration.last_error,
          })}
        </p>
      )}
    </Card>
  );
}