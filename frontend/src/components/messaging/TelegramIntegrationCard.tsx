'use client';

import { formatDateTime } from '@/lib/utils';
import { FormEvent, useCallback, useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { Badge, Button, Card, Checkbox, Input } from '@/components/ui';
import {
  TelegramChat,
  TelegramIntegration,
  messagingApi,
} from '@/lib/api/endpoints/messaging';
import { apiErrorMessage } from '@/lib/api/client';
import { scheduleScrollToFirstFieldError } from '@/lib/forms/scrollToFirstFieldError';
import { useScrollToFieldErrors } from '@/lib/forms/useScrollToFieldErrors';

const TOKEN_RE = /^\d+:[A-Za-z0-9_-]+$/;
const CHAT_ID_RE = /^-?\d+$/;

interface TelegramIntegrationCardProps {
  organizationId: string;
}

export function TelegramIntegrationCard({ organizationId }: TelegramIntegrationCardProps) {
  const t = useTranslations('Messaging.telegram');
  const [integration, setIntegration] = useState<TelegramIntegration | null>(null);
  const [chats, setChats] = useState<TelegramChat[]>([]);
  const [botToken, setBotToken] = useState('');
  const [newLabel, setNewLabel] = useState('');
  const [newChatId, setNewChatId] = useState('');
  const [testChatId, setTestChatId] = useState('');
  const [enabled, setEnabled] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [savingToken, setSavingToken] = useState(false);
  const [adding, setAdding] = useState(false);
  const [testing, setTesting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [tokenError, setTokenError] = useState<string | null>(null);
  const [chatLabelError, setChatLabelError] = useState<string | null>(null);
  const [chatIdError, setChatIdError] = useState<string | null>(null);
  const [testMessage, setTestMessage] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [tokenSaved, setTokenSaved] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    const [intRes, chatsRes] = await Promise.all([
      messagingApi.getTelegramIntegration(organizationId),
      messagingApi.listTelegramChats(organizationId),
    ]);
    if (intRes.error) {
      setError(apiErrorMessage(intRes.error));
      setIntegration(null);
    } else if (intRes.data) {
      setIntegration(intRes.data);
      setEnabled(intRes.data.enabled);
    }
    if (chatsRes.data) {
      setChats(chatsRes.data);
      if (!testChatId && chatsRes.data[0]) {
        setTestChatId(chatsRes.data[0].id);
      }
    }
    setLoading(false);
  }, [organizationId, testChatId]);

  useEffect(() => {
    void load();
  }, [load]);

  useScrollToFieldErrors({ tokenError, chatLabelError, chatIdError });

  const onSaveToken = async () => {
    setTokenError(null);
    setError(null);
    setTokenSaved(false);
    const trimmed = botToken.trim();
    if (!TOKEN_RE.test(trimmed)) {
      setTokenError(t('invalidToken'));
      scheduleScrollToFirstFieldError();
      return;
    }
    setSavingToken(true);
    const res = await messagingApi.updateTelegramIntegration(organizationId, {
      bot_token: trimmed,
    });
    if (res.error) {
      setError(apiErrorMessage(res.error));
    } else if (res.data) {
      setIntegration(res.data);
      setBotToken('');
      setTokenSaved(true);
    }
    setSavingToken(false);
  };

  const onSaveEnabled = async (event: FormEvent) => {
    event.preventDefault();
    setSaved(false);
    setError(null);
    setSaving(true);
    const res = await messagingApi.updateTelegramIntegration(organizationId, { enabled });
    if (res.error) {
      setError(apiErrorMessage(res.error));
    } else if (res.data) {
      setIntegration(res.data);
      setEnabled(res.data.enabled);
      setSaved(true);
    }
    setSaving(false);
  };

  const onAddChat = async () => {
    setChatLabelError(null);
    setChatIdError(null);
    setError(null);
    const trimmedLabel = newLabel.trim();
    const trimmedChatId = newChatId.trim();
    if (!trimmedLabel) {
      setChatLabelError(t('labelRequired'));
      scheduleScrollToFirstFieldError();
      return;
    }
    if (!CHAT_ID_RE.test(trimmedChatId)) {
      setChatIdError(t('invalidChatId'));
      scheduleScrollToFirstFieldError();
      return;
    }
    setAdding(true);
    const res = await messagingApi.createTelegramChat(organizationId, {
      label: trimmedLabel,
      chat_id: trimmedChatId,
    });
    if (res.error) {
      setError(apiErrorMessage(res.error));
    } else {
      setNewLabel('');
      setNewChatId('');
      await load();
    }
    setAdding(false);
  };

  const onRemoveChat = async (id: string) => {
    setSaving(true);
    setError(null);
    const res = await messagingApi.deleteTelegramChat(organizationId, id);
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
    const res = await messagingApi.testTelegramIntegration(
      organizationId,
      testChatId || undefined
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

  const hasToken = integration?.has_bot_token ?? false;
  const hasChats = (integration?.chat_count ?? chats.length) > 0;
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
      <p className="text-xs text-slate-500 dark:text-slate-400">{t('setupHint')}</p>

      <div className="space-y-2 rounded-lg border border-dashed border-slate-300 dark:border-slate-600 p-3">
        <p className="text-sm font-medium">{t('botToken')}</p>
        {integration?.masked_bot_token ? (
          <p className="font-mono text-xs text-slate-500">{integration.masked_bot_token}</p>
        ) : (
          <p className="text-sm text-slate-500">{t('noToken')}</p>
        )}
        <Input
          type="password"
          name="telegramBotToken"
          value={botToken}
          error={tokenError ?? undefined}
          onChange={(e) => {
            setTokenError(null);
            setBotToken(e.target.value);
          }}
          placeholder={t('tokenPlaceholder')}
          aria-label={t('botToken')}
          autoComplete="off"
        />
        <Button type="button" variant="secondary" size="sm" disabled={savingToken} onClick={() => void onSaveToken()}>
          {savingToken ? t('saving') : t('saveToken')}
        </Button>
        {tokenSaved ? <p className="text-sm text-green-700 dark:text-green-400">{t('tokenSaved')}</p> : null}
      </div>

      <div className="space-y-2">
        <p className="text-sm font-medium text-slate-700 dark:text-slate-200">{t('chatsList')}</p>
        {chats.length === 0 ? (
          <p className="text-sm text-slate-500">{t('noChats')}</p>
        ) : (
          <ul className="space-y-2">
            {chats.map((chat) => (
              <li
                key={chat.id}
                className="flex flex-wrap items-center gap-2 rounded border border-slate-200 dark:border-slate-700 px-3 py-2 text-sm"
              >
                <span className="font-medium">{chat.label}</span>
                <span className="font-mono text-xs text-slate-500">{chat.chat_id}</span>
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  disabled={saving}
                  onClick={() => void onRemoveChat(chat.id)}
                >
                  {t('removeChat')}
                </Button>
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="space-y-2 rounded-lg border border-dashed border-slate-300 dark:border-slate-600 p-3">
        <p className="text-sm font-medium">{t('addChat')}</p>
        <Input
          name="telegramChatLabel"
          value={newLabel}
          error={chatLabelError ?? undefined}
          onChange={(e) => {
            setChatLabelError(null);
            setNewLabel(e.target.value);
          }}
          placeholder={t('chatLabelName')}
          aria-label={t('chatLabelName')}
          disabled={!hasToken}
        />
        <Input
          name="telegramChatId"
          value={newChatId}
          error={chatIdError ?? undefined}
          onChange={(e) => {
            setChatIdError(null);
            setNewChatId(e.target.value);
          }}
          placeholder={t('chatIdPlaceholder')}
          aria-label={t('chatIdLabel')}
          disabled={!hasToken}
        />
        <Button
          type="button"
          variant="secondary"
          size="sm"
          disabled={adding || !hasToken}
          onClick={() => void onAddChat()}
        >
          {adding ? t('saving') : t('addChatButton')}
        </Button>
      </div>

      <form onSubmit={(e) => void onSaveEnabled(e)} className="space-y-3">
        <Checkbox
          name="telegramEnabled"
          checked={enabled}
          onChange={(e) => setEnabled(e.target.checked)}
          label={t('enabled')}
          disabled={!hasToken || !hasChats}
        />
        {error && <p className="text-sm text-red-600 dark:text-red-400">{error}</p>}
        {saved && <p className="text-sm text-green-700 dark:text-green-400">{t('saved')}</p>}
        <div className="flex flex-wrap gap-2 items-center">
          <Button type="submit" variant="primary" disabled={saving}>
            {saving ? t('saving') : t('save')}
          </Button>
          {hasToken && hasChats ? (
            <>
              <select
                className="rounded border border-slate-300 dark:border-slate-600 bg-transparent px-2 py-1 text-sm"
                value={testChatId}
                onChange={(e) => setTestChatId(e.target.value)}
                aria-label={t('testChatSelect')}
              >
                {chats.map((chat) => (
                  <option key={chat.id} value={chat.id}>
                    {chat.label}
                  </option>
                ))}
              </select>
              <Button
                type="button"
                variant="secondary"
                disabled={testing || !testChatId}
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