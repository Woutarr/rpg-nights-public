'use client';

import { FormEvent, useCallback, useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { Badge, Button, Card, Checkbox, Input } from '@/components/ui';
import {
  DiscordIntegration,
  messagingApi,
} from '@/lib/api/endpoints/messaging';
import { apiErrorMessage } from '@/lib/api/client';

const WEBHOOK_RE =
  /^https:\/\/(?:discord\.com|discordapp\.com|ptb\.discord\.com|canary\.discord\.com)\/api\/webhooks\/\d+\/[\w-]+$/;

interface DiscordIntegrationCardProps {
  organizationId: string;
}

export function DiscordIntegrationCard({ organizationId }: DiscordIntegrationCardProps) {
  const t = useTranslations('Messaging.discord');
  const [integration, setIntegration] = useState<DiscordIntegration | null>(null);
  const [webhookUrl, setWebhookUrl] = useState('');
  const [enabled, setEnabled] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [validationError, setValidationError] = useState<string | null>(null);
  const [testMessage, setTestMessage] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    const res = await messagingApi.getDiscordIntegration(organizationId);
    if (res.error) {
      setError(apiErrorMessage(res.error));
      setIntegration(null);
    } else if (res.data) {
      setIntegration(res.data);
      setEnabled(res.data.enabled);
    }
    setLoading(false);
  }, [organizationId]);

  useEffect(() => {
    void load();
  }, [load]);

  const onSave = async (event: FormEvent) => {
    event.preventDefault();
    setValidationError(null);
    setSaved(false);
    setError(null);
    const trimmed = webhookUrl.trim();
    if (trimmed && !WEBHOOK_RE.test(trimmed)) {
      setValidationError(t('invalidWebhook'));
      return;
    }
    setSaving(true);
    const payload: { webhook_url?: string; enabled?: boolean } = { enabled };
    if (trimmed) {
      payload.webhook_url = trimmed;
    }
    const res = await messagingApi.updateDiscordIntegration(organizationId, payload);
    if (res.error) {
      setError(apiErrorMessage(res.error));
    } else if (res.data) {
      setIntegration(res.data);
      setEnabled(res.data.enabled);
      setWebhookUrl('');
      setSaved(true);
    }
    setSaving(false);
  };

  const onRemoveWebhook = async () => {
    setSaving(true);
    setError(null);
    const res = await messagingApi.deleteDiscordWebhook(organizationId);
    if (res.error) {
      setError(apiErrorMessage(res.error));
    } else if (res.data) {
      setIntegration(res.data);
      setEnabled(false);
      setWebhookUrl('');
    }
    setSaving(false);
  };

  const onTest = async () => {
    setTesting(true);
    setTestMessage(null);
    setError(null);
    const res = await messagingApi.testDiscordIntegration(organizationId);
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

  const hasWebhook = integration?.has_webhook ?? false;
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

      {integration?.masked_webhook && (
        <p className="text-sm font-mono text-slate-700 dark:text-slate-200">
          {integration.masked_webhook}
        </p>
      )}

      <form onSubmit={(e) => void onSave(e)} className="space-y-3">
        <Input
          type="url"
          value={webhookUrl}
          onChange={(e) => setWebhookUrl(e.target.value)}
          placeholder={t('webhookPlaceholder')}
          aria-label={t('webhookLabel')}
        />
        <Checkbox
          name="discordEnabled"
          checked={enabled}
          onChange={(e) => setEnabled(e.target.checked)}
          label={t('enabled')}
          disabled={!hasWebhook && !webhookUrl.trim()}
        />
        {validationError && (
          <p className="text-sm text-red-600 dark:text-red-400">{validationError}</p>
        )}
        {error && <p className="text-sm text-red-600 dark:text-red-400">{error}</p>}
        {saved && <p className="text-sm text-green-700 dark:text-green-400">{t('saved')}</p>}
        <div className="flex flex-wrap gap-2">
          <Button type="submit" variant="primary" disabled={saving}>
            {saving ? t('saving') : t('save')}
          </Button>
          {hasWebhook && (
            <Button type="button" variant="secondary" disabled={saving} onClick={() => void onRemoveWebhook()}>
              {t('removeWebhook')}
            </Button>
          )}
          <Button
            type="button"
            variant="secondary"
            disabled={testing || !hasWebhook}
            onClick={() => void onTest()}
          >
            {testing ? t('testing') : t('sendTest')}
          </Button>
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
          {t('lastSuccess', { time: new Date(integration.last_success_at).toLocaleString() })}
        </p>
      )}
      {integration?.last_error && (
        <p className="text-xs text-red-600 dark:text-red-400">
          {t('lastError', {
            time: integration.last_error_at
              ? new Date(integration.last_error_at).toLocaleString()
              : '—',
            message: integration.last_error,
          })}
        </p>
      )}
      {integration?.configured_by_name && integration.configured_at && (
        <p className="text-xs text-slate-500 dark:text-slate-400">
          {t('configuredBy', {
            name: integration.configured_by_name,
            time: new Date(integration.configured_at).toLocaleString(),
          })}
        </p>
      )}
    </Card>
  );
}