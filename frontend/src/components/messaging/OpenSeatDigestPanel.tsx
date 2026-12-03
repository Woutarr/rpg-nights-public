'use client';

import { useCallback, useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { Button, Card } from '@/components/ui';
import { messagingApi, DigestPreview } from '@/lib/api/endpoints/messaging';
import { apiErrorMessage } from '@/lib/api/client';

interface OpenSeatDigestPanelProps {
  organizationId: string;
  messageType?: string;
  allowCopy?: boolean;
}

export function OpenSeatDigestPanel({
  organizationId,
  messageType = 'OPEN_SEAT_DIGEST',
  allowCopy = true,
}: OpenSeatDigestPanelProps) {
  const t = useTranslations('Messaging');
  const [preview, setPreview] = useState<DigestPreview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [copiedPart, setCopiedPart] = useState<number | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    const res =
      messageType === 'OPEN_SEAT_DIGEST'
        ? await messagingApi.getDigestPreview(organizationId)
        : await messagingApi.getMessagePreview(organizationId, messageType);
    if (res.error) {
      setError(apiErrorMessage(res.error));
      setPreview(null);
    } else {
      setPreview(res.data ?? null);
    }
    setLoading(false);
  }, [organizationId, messageType]);

  useEffect(() => {
    void load();
  }, [load]);

  const copyPart = async (index: number, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedPart(index);
      setTimeout(() => setCopiedPart(null), 2000);
    } catch {
      setError(t('copyFailed'));
    }
  };

  const empty = preview?.empty ?? true;
  const parts = preview?.parts ?? [];

  return (
    <Card className="p-4 space-y-4">
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-lg font-semibold text-slate-900 dark:text-white">
          {t('digestTitle')}
        </h2>
        <Button variant="secondary" size="sm" onClick={() => void load()} disabled={loading}>
          {t('refresh')}
        </Button>
      </div>

      {loading && <p className="text-sm text-slate-600 dark:text-slate-300">{t('loading')}</p>}
      {error && (
        <p className="text-sm text-red-600 dark:text-red-400" role="alert">
          {error}
        </p>
      )}

      {!loading && !error && empty && (
        <p className="text-sm text-slate-600 dark:text-slate-300">{t('emptyDigest')}</p>
      )}

      {!loading && !error && !empty && (
        <DigestPreviewParts
          parts={parts}
          copiedPart={copiedPart}
          onCopy={copyPart}
          t={t}
          allowCopy={allowCopy}
        />
      )}
    </Card>
  );
}

function DigestPreviewParts({
  parts,
  copiedPart,
  onCopy,
  t,
  allowCopy = true,
}: {
  parts: string[];
  copiedPart: number | null;
  onCopy: (index: number, text: string) => void;
  t: ReturnType<typeof useTranslations<'Messaging'>>;
  allowCopy?: boolean;
}) {
  return (
    <div className="space-y-4">
      {parts.map((part, index) => (
        <div key={index} className="space-y-2">
          <p className="text-xs font-medium text-slate-500 dark:text-slate-400">
            {t('partLabel', { index: index + 1, total: parts.length })}
          </p>
          <pre className="whitespace-pre-wrap text-sm rounded-md p-3 bg-slate-100 dark:bg-slate-800 text-slate-800 dark:text-slate-100">
            {part}
          </pre>
          {allowCopy ? (
            <Button
              variant="primary"
              size="sm"
              onClick={() => void onCopy(index, part)}
              disabled={parts.length === 0}
            >
              {copiedPart === index ? t('copied') : t('copyPart')}
            </Button>
          ) : null}
        </div>
      ))}
    </div>
  );
}