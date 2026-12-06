'use client';

import { useState } from 'react';
import { QRCodeSVG } from 'qrcode.react';
import { useTranslations } from 'next-intl';
import { authApi, setAccessToken } from '@/lib/api';
import { Button, Input } from '@/components/ui';
import { mapPasswordOrCodeError } from '@/lib/forms/mapAuthFieldErrors';
import { useScrollToFieldErrors } from '@/lib/forms/useScrollToFieldErrors';

type Props = {
  mfaToken: string;
  totpEnrolled: boolean;
  onSuccess: () => void;
  onCancel: () => void;
};

export function SuperAdminMfaStep({
  mfaToken,
  totpEnrolled,
  onSuccess,
  onCancel,
}: Props) {
  const t = useTranslations('Auth.mfa');
  const [code, setCode] = useState('');
  const [manualSecret, setManualSecret] = useState<string | null>(null);
  const [provisioningUri, setProvisioningUri] = useState<string | null>(null);
  const [backupCodes, setBackupCodes] = useState<string[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [codeError, setCodeError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useScrollToFieldErrors(codeError);

  const startSetup = async () => {
    setError(null);
    setLoading(true);
    const res = await authApi.mfaSetupStart(mfaToken);
    setLoading(false);
    if (res.error) {
      setError(res.error.message);
      return;
    }
    if (res.data) {
      setManualSecret(res.data.manual_secret);
      setProvisioningUri(res.data.provisioning_uri);
    }
  };

  const submitCode = async () => {
    setError(null);
    setCodeError(null);
    setLoading(true);
    const res = totpEnrolled
      ? await authApi.mfaVerify(mfaToken, code)
      : await authApi.mfaSetupConfirm(mfaToken, code);
    setLoading(false);
    if (res.error) {
      const mapped = mapPasswordOrCodeError(res.error.message);
      setCodeError(mapped.code ?? res.error.message);
      setError(mapped.form ?? (mapped.code ? null : res.error.message));
      return;
    }
    if (res.data?.access_token) {
      setAccessToken(res.data.access_token);
      if (res.data.backup_codes?.length) {
        setBackupCodes(res.data.backup_codes);
        return;
      }
      onSuccess();
    }
  };

  if (backupCodes) {
    return (
      <div className="space-y-4">
        <p className="text-sm" style={{ color: 'var(--color-text-secondary)' }}>
          {t('backupCodesHint')}
        </p>
        <ul className="rounded-lg border p-3 font-mono text-sm space-y-1">
          {backupCodes.map((c) => (
            <li key={c}>{c}</li>
          ))}
        </ul>
        <Button type="button" variant="primary" className="w-full" onClick={onSuccess}>
          {t('continueLogin')}
        </Button>
      </div>
    );
  }

  const needsEnrollment = !totpEnrolled;

  return (
    <div className="space-y-4">
      {error && (
        <div className="p-3 bg-red-500/10 border border-red-500/30 rounded-lg text-red-400 text-sm">
          {error}
        </div>
      )}

      {needsEnrollment && !manualSecret ? (
        <>
          <p className="text-sm" style={{ color: 'var(--color-text-secondary)' }}>
            {t('enrollIntro')}
          </p>
          <Button type="button" variant="primary" className="w-full" disabled={loading} onClick={startSetup}>
            {loading ? '...' : t('startSetup')}
          </Button>
        </>
      ) : null}

      {manualSecret ? (
        <div className="text-sm space-y-3" style={{ color: 'var(--color-text-secondary)' }}>
          <p>{t('scanHint')}</p>
          {provisioningUri ? (
            <div className="flex justify-center rounded-lg bg-white p-4">
              <QRCodeSVG
                value={provisioningUri}
                size={200}
                level="M"
                aria-label={t('qrAriaLabel')}
              />
            </div>
          ) : null}
          <div className="space-y-1">
            <p className="text-xs font-medium">{t('manualKeyLabel')}</p>
            <p className="font-mono break-all text-xs">{manualSecret}</p>
          </div>
        </div>
      ) : null}

      {(totpEnrolled || manualSecret) && (
        <Input
          name="totpCode"
          type="text"
          inputMode="numeric"
          autoComplete="one-time-code"
          label={t('codeLabel')}
          value={code}
          error={codeError ?? undefined}
          onChange={(e) => {
            setCodeError(null);
            setCode(e.target.value);
          }}
          autoFocus
        />
      )}

      <div className="flex gap-2">
        <Button type="button" variant="secondary" className="flex-1" onClick={onCancel}>
          {t('back')}
        </Button>
        {(totpEnrolled || manualSecret) && (
          <Button
            type="button"
            variant="primary"
            className="flex-1"
            disabled={loading || !code.trim()}
            onClick={submitCode}
          >
            {loading ? '...' : t('verify')}
          </Button>
        )}
      </div>
    </div>
  );
}