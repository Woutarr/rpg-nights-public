'use client';

import { useEffect, useMemo, useRef, useState } from 'react';
import { useTranslations } from 'next-intl';
import { Button, Input } from '@/components/ui';
import { nightsApi } from '@/lib/api';

function isUploadedMediaUrl(url: string | null | undefined): boolean {
  return Boolean(url?.includes('/api/v1/media/'));
}

export interface NightTableCoverFieldsProps {
  tableId?: string;
  gameSystemImageUrl?: string | null;
  tableImageUrl?: string | null;
  tableImageExternalUrl?: string | null;
  disabled?: boolean;
  /** Pending file before the table exists (suggest flow). */
  pendingFile?: File | null;
  onPendingFileChange?: (file: File | null) => void;
  onCoverChange?: () => void;
  onLinkDraftChange?: (url: string) => void;
}

export function NightTableCoverFields({
  tableId,
  gameSystemImageUrl,
  tableImageUrl,
  tableImageExternalUrl,
  disabled,
  pendingFile,
  onPendingFileChange,
  onCoverChange,
  onLinkDraftChange,
}: NightTableCoverFieldsProps) {
  const t = useTranslations('Nights');
  const fileRef = useRef<HTMLInputElement | null>(null);
  const [urlDraft, setUrlDraft] = useState(tableImageExternalUrl ?? '');
  const [busy, setBusy] = useState(false);
  const [objectUrl, setObjectUrl] = useState<string | null>(null);

  useEffect(() => {
    setUrlDraft(tableImageExternalUrl ?? '');
  }, [tableImageExternalUrl, tableId]);

  useEffect(() => {
    if (!pendingFile) {
      setObjectUrl(null);
      return;
    }
    const url = URL.createObjectURL(pendingFile);
    setObjectUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [pendingFile]);

  const previewUrl = useMemo(() => {
    if (objectUrl) return objectUrl;
    if (tableImageUrl) return tableImageUrl;
    if (urlDraft.trim() && !tableId) return urlDraft.trim();
    return gameSystemImageUrl ?? null;
  }, [objectUrl, tableImageUrl, urlDraft, tableId, gameSystemImageUrl]);

  const hasCustomTableCover = Boolean(
    tableImageUrl || pendingFile || (tableImageExternalUrl && tableImageExternalUrl.trim())
  );

  const onFileChosen = async (file: File | undefined) => {
    if (!file || disabled) return;
    if (!tableId) {
      onPendingFileChange?.(file);
      return;
    }
    setBusy(true);
    try {
      await nightsApi.uploadNightTableImage(tableId, file);
      onCoverChange?.();
    } finally {
      setBusy(false);
      if (fileRef.current) fileRef.current.value = '';
    }
  };

  const clearCover = async () => {
    if (disabled) return;
    onPendingFileChange?.(null);
    if (!tableId) {
      setUrlDraft('');
      return;
    }
    setBusy(true);
    try {
      if (isUploadedMediaUrl(tableImageUrl)) {
        await nightsApi.deleteNightTableImage(tableId);
      } else if (tableImageExternalUrl) {
        await nightsApi.setNightTableImageUrl(tableId, null);
      }
      setUrlDraft('');
      onCoverChange?.();
    } finally {
      setBusy(false);
    }
  };

  const saveUrl = async () => {
    if (!tableId || disabled) return;
    setBusy(true);
    try {
      const trimmed = urlDraft.trim();
      await nightsApi.setNightTableImageUrl(tableId, trimmed || null);
      onCoverChange?.();
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-3">
      <p className="text-sm font-medium text-slate-700 dark:text-slate-300">
        {t('sessionCover')}
      </p>
      <p className="text-xs text-slate-500 dark:text-slate-400">{t('sessionCoverHint')}</p>
      <div className="flex items-center gap-3">
        {previewUrl ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={previewUrl}
            alt=""
            className="h-16 w-16 shrink-0 object-contain rounded border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900"
          />
        ) : (
          <span
            className="flex h-16 w-16 items-center justify-center text-2xl rounded border border-slate-200 dark:border-slate-700"
            aria-hidden
          >
            🎲
          </span>
        )}
        <div className="flex flex-wrap gap-2">
          <input
            ref={fileRef}
            type="file"
            accept="image/png,image/jpeg,image/webp"
            className="hidden"
            disabled={disabled || busy}
            onChange={(e) => void onFileChosen(e.target.files?.[0])}
          />
          <Button
            type="button"
            size="sm"
            variant="secondary"
            disabled={disabled || busy}
            onClick={() => fileRef.current?.click()}
          >
            {t('sessionCoverUpload')}
          </Button>
          {hasCustomTableCover && (
            <Button
              type="button"
              size="sm"
              variant="ghost"
              disabled={disabled || busy}
              onClick={() => void clearCover()}
            >
              {t('sessionCoverRemove')}
            </Button>
          )}
        </div>
      </div>
      <Input
        label={t('sessionCoverLink')}
        value={urlDraft}
        disabled={disabled || busy}
        onChange={(e) => {
          setUrlDraft(e.target.value);
          onLinkDraftChange?.(e.target.value);
        }}
        placeholder="https://..."
      />
      {tableId && (
        <Button
          type="button"
          size="sm"
          variant="secondary"
          disabled={disabled || busy}
          onClick={() => void saveUrl()}
        >
          {t('sessionCoverSaveLink')}
        </Button>
      )}
    </div>
  );
}