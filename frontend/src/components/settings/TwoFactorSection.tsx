'use client';

import { useCallback, useEffect, useState } from 'react';
import { QRCodeSVG } from 'qrcode.react';
import { useTranslations } from 'next-intl';
import { userApi } from '@/lib/api';
import type { MfaAccountStatus } from '@/lib/api/types';
import { Button, Input } from '@/components/ui';
import { mapPasswordOrCodeError } from '@/lib/forms/mapAuthFieldErrors';
import { useScrollToFieldErrors } from '@/lib/forms/useScrollToFieldErrors';

export function TwoFactorSection() {
  const t = useTranslations('Settings');
  const [status, setStatus] = useState<MfaAccountStatus | null>(null);
  const [loadingStatus, setLoadingStatus] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const [setupPassword, setSetupPassword] = useState('');
  const [manualSecret, setManualSecret] = useState<string | null>(null);
  const [provisioningUri, setProvisioningUri] = useState<string | null>(null);
  const [totpCode, setTotpCode] = useState('');
  const [backupCodes, setBackupCodes] = useState<string[] | null>(null);

  const [actionPassword, setActionPassword] = useState('');
  const [actionCode, setActionCode] = useState('');
  const [actionMode, setActionMode] = useState<'regenerate' | 'disable' | null>(null);
  const [setupPasswordError, setSetupPasswordError] = useState<string | null>(null);
  const [totpCodeError, setTotpCodeError] = useState<string | null>(null);
  const [actionPasswordError, setActionPasswordError] = useState<string | null>(null);
  const [actionCodeError, setActionCodeError] = useState<string | null>(null);

  useScrollToFieldErrors({
    setupPasswordError,
    totpCodeError,
    actionPasswordError,
    actionCodeError,
  });

  const refreshStatus = useCallback(async () => {
    setLoadingStatus(true);
    const res = await userApi.getMfaStatus();
    setLoadingStatus(false);
    if (res.error) {
      setError(res.error.message || t('twoFactorLoadError'));
      return;
    }
    if (res.data) {
      setStatus(res.data);
    }
  }, [t]);

  useEffect(() => {
    void refreshStatus();
  }, [refreshStatus]);

  const resetSetupState = () => {
    setSetupPassword('');
    setManualSecret(null);
    setProvisioningUri(null);
    setTotpCode('');
  };

  const startSetup = async () => {
    setError(null);
    setSetupPasswordError(null);
    setBusy(true);
    const res = await userApi.startMfaSetup(setupPassword);
    setBusy(false);
    if (res.error) {
      const mapped = mapPasswordOrCodeError(res.error.message || t('twoFactorSetupError'));
      setSetupPasswordError(mapped.password ?? null);
      setError(mapped.form ?? (mapped.password ? null : res.error.message || t('twoFactorSetupError')));
      return;
    }
    if (res.data) {
      setManualSecret(res.data.manual_secret);
      setProvisioningUri(res.data.provisioning_uri);
    }
  };

  const confirmSetup = async () => {
    setError(null);
    setTotpCodeError(null);
    setBusy(true);
    const res = await userApi.confirmMfaSetup(totpCode);
    setBusy(false);
    if (res.error) {
      const mapped = mapPasswordOrCodeError(res.error.message || t('twoFactorConfirmError'));
      setTotpCodeError(mapped.code ?? null);
      setError(mapped.form ?? (mapped.code ? null : res.error.message || t('twoFactorConfirmError')));
      return;
    }
    if (res.data?.backup_codes?.length) {
      setBackupCodes(res.data.backup_codes);
      resetSetupState();
      await refreshStatus();
    }
  };

  const runSensitiveAction = async () => {
    if (!actionMode) return;
    setError(null);
    setActionPasswordError(null);
    setActionCodeError(null);
    setBusy(true);
    const res =
      actionMode === 'disable'
        ? await userApi.disableMfa(actionPassword, actionCode)
        : await userApi.regenerateMfaBackupCodes(actionPassword, actionCode);
    setBusy(false);
    if (res.error) {
      const msg = res.error.message || t('twoFactorActionError');
      const mapped = mapPasswordOrCodeError(msg);
      setActionPasswordError(mapped.password ?? null);
      setActionCodeError(mapped.code ?? null);
      setError(mapped.form ?? (mapped.password || mapped.code ? null : msg));
      return;
    }
    if (actionMode === 'regenerate' && res.data?.backup_codes?.length) {
      setBackupCodes(res.data.backup_codes);
    }
    setActionMode(null);
    setActionPassword('');
    setActionCode('');
    resetSetupState();
    await refreshStatus();
  };

  if (loadingStatus && !status) {
    return (
      <p className="text-sm" style={{ color: 'var(--color-text-secondary)' }}>
        {t('twoFactorLoading')}
      </p>
    );
  }

  if (backupCodes) {
    return (
      <div className="space-y-4">
        <p className="text-sm" style={{ color: 'var(--color-text-secondary)' }}>
          {t('twoFactorBackupCodesHint')}
        </p>
        <ul className="rounded-lg border p-3 font-mono text-sm space-y-1">
          {backupCodes.map((c) => (
            <li key={c}>{c}</li>
          ))}
        </ul>
        <Button
          type="button"
          variant="primary"
          onClick={() => setBackupCodes(null)}
        >
          {t('twoFactorBackupCodesDone')}
        </Button>
      </div>
    );
  }

  const enabled = status?.enabled;

  return (
    <div className="space-y-4">
      {error && (
        <div className="p-3 bg-red-500/10 border border-red-500/30 rounded-lg text-red-600 dark:text-red-400 text-sm">
          {error}
        </div>
      )}

      <p className="text-sm" style={{ color: 'var(--color-text-secondary)' }}>
        {enabled ? t('twoFactorEnabledDescription') : t('twoFactorDisabledDescription')}
      </p>

      {enabled && status ? (
        <p className="text-sm font-medium" style={{ color: 'var(--color-text-primary)' }}>
          {t('twoFactorBackupCodesRemaining', { count: status.unused_backup_codes })}
        </p>
      ) : null}

      {!enabled && !manualSecret ? (
        <>
          <Input
            type="password"
            name="mfaSetupPassword"
            label={t('currentPassword')}
            value={setupPassword}
            error={setupPasswordError ?? undefined}
            onChange={(e) => {
              setSetupPasswordError(null);
              setSetupPassword(e.target.value);
            }}
            autoComplete="current-password"
          />
          <Button
            type="button"
            variant="primary"
            disabled={busy || !setupPassword}
            onClick={startSetup}
          >
            {busy ? t('twoFactorSettingUp') : t('twoFactorStartSetup')}
          </Button>
        </>
      ) : null}

      {!enabled && manualSecret ? (
        <div className="text-sm space-y-3" style={{ color: 'var(--color-text-secondary)' }}>
          <p>{t('twoFactorScanHint')}</p>
          {provisioningUri ? (
            <div className="flex justify-center rounded-lg bg-white p-4">
              <QRCodeSVG
                value={provisioningUri}
                size={200}
                level="M"
                aria-label={t('twoFactorQrAria')}
              />
            </div>
          ) : null}
          <div className="space-y-1">
            <p className="text-xs font-medium">{t('twoFactorManualKey')}</p>
            <p className="font-mono break-all text-xs">{manualSecret}</p>
          </div>
          <Input
            type="text"
            name="mfaConfirmCode"
            inputMode="numeric"
            autoComplete="one-time-code"
            label={t('twoFactorCodeLabel')}
            value={totpCode}
            error={totpCodeError ?? undefined}
            onChange={(e) => {
              setTotpCodeError(null);
              setTotpCode(e.target.value);
            }}
          />
          <div className="flex gap-2">
            <Button type="button" variant="secondary" onClick={resetSetupState}>
              {t('twoFactorCancelSetup')}
            </Button>
            <Button
              type="button"
              variant="primary"
              disabled={busy || !totpCode.trim()}
              onClick={confirmSetup}
            >
              {busy ? t('twoFactorConfirming') : t('twoFactorConfirmSetup')}
            </Button>
          </div>
        </div>
      ) : null}

      {enabled ? (
        <div className="space-y-4">
          {status && !status.can_disable ? (
            <p className="text-sm" style={{ color: 'var(--color-text-secondary)' }}>
              {t('twoFactorRequiredNotice')}
            </p>
          ) : null}

          {actionMode ? (
            <div className="space-y-3 rounded-lg border p-4">
              <p className="text-sm font-medium" style={{ color: 'var(--color-text-primary)' }}>
                {actionMode === 'disable'
                  ? t('twoFactorDisableTitle')
                  : t('twoFactorRegenerateTitle')}
              </p>
              <Input
                type="password"
                name="mfaActionPassword"
                label={t('currentPassword')}
                value={actionPassword}
                error={actionPasswordError ?? undefined}
                onChange={(e) => {
                  setActionPasswordError(null);
                  setActionPassword(e.target.value);
                }}
                autoComplete="current-password"
              />
              <Input
                type="text"
                name="mfaActionCode"
                inputMode="numeric"
                autoComplete="one-time-code"
                label={t('twoFactorCodeLabel')}
                value={actionCode}
                error={actionCodeError ?? undefined}
                onChange={(e) => {
                  setActionCodeError(null);
                  setActionCode(e.target.value);
                }}
              />
              <div className="flex gap-2">
                <Button
                  type="button"
                  variant="secondary"
                  onClick={() => {
                    setActionMode(null);
                    setActionPassword('');
                    setActionCode('');
                  }}
                >
                  {t('twoFactorCancelSetup')}
                </Button>
                <Button
                  type="button"
                  variant="primary"
                  disabled={busy || !actionPassword || !actionCode.trim()}
                  onClick={runSensitiveAction}
                >
                  {busy ? t('twoFactorConfirming') : t('twoFactorConfirm')}
                </Button>
              </div>
            </div>
          ) : (
            <div className="flex flex-wrap gap-2">
              <Button
                type="button"
                variant="secondary"
                onClick={() => setActionMode('regenerate')}
              >
                {t('twoFactorRegenerateBackupCodes')}
              </Button>
              {status?.can_disable ? (
                <Button
                  type="button"
                  variant="secondary"
                  onClick={() => setActionMode('disable')}
                >
                  {t('twoFactorDisable')}
                </Button>
              ) : null}
            </div>
          )}
        </div>
      ) : null}
    </div>
  );
}