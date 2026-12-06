'use client';

import { useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { Checkbox, Input, Select } from '@/components/ui';
import { nightsApi, GameSystem } from '@/lib/api';
import { clampAgeInput, type SeriesAgeBounds } from '@/lib/nights/seriesAgeForm';
import type { NightTableSessionFieldErrors } from '@/lib/nights/nightTableFieldErrors';
import { RichTextEditor } from './RichTextEditor';

export interface NightTableFormValues {
  title: string;
  gameSystemName: string;
  language: 'nl' | 'en';
  maxPlayers: number;
  useMinPlayers: boolean;
  minPlayers: number | '';
  useAgeLimit: boolean;
  minAge: number | '';
  useMaxAge: boolean;
  maxAge: number | '';
  description: string;
}

interface NightTableFormFieldsProps {
  values: NightTableFormValues;
  onChange: (values: NightTableFormValues) => void;
  roomTableMaxPlayers?: number | null;
  seriesAgeBounds?: SeriesAgeBounds;
  fieldErrors?: NightTableSessionFieldErrors;
  onClearFieldError?: (field: keyof NightTableSessionFieldErrors) => void;
}

export function NightTableFormFields({
  values,
  onChange,
  roomTableMaxPlayers,
  seriesAgeBounds = {},
  fieldErrors = {},
  onClearFieldError,
}: NightTableFormFieldsProps) {
  const t = useTranslations('Nights');
  const [systems, setSystems] = useState<GameSystem[]>([]);

  useEffect(() => {
    if (values.gameSystemName.length < 2) {
      setSystems([]);
      return;
    }
    const handle = setTimeout(() => {
      nightsApi.searchGameSystems(values.gameSystemName).then((res) => {
        if (res.data) setSystems(res.data);
      });
    }, 200);
    return () => clearTimeout(handle);
  }, [values.gameSystemName]);

  const seriesMinRequired = seriesAgeBounds.seriesMinAge != null;
  const seriesMaxRequired = seriesAgeBounds.seriesMaxAge != null;
  const effectiveMaxPlayersCap = roomTableMaxPlayers ?? 20;

  const patch = (partial: Partial<NightTableFormValues>) => {
    onChange({ ...values, ...partial });
  };

  const clearFor = (keys: (keyof NightTableSessionFieldErrors)[]) => {
    keys.forEach((k) => onClearFieldError?.(k));
  };

  return (
    <div className="space-y-4">
      <Input
        label="Title"
        name="nightTableTitle"
        value={values.title}
        error={fieldErrors.title}
        onChange={(e) => {
          clearFor(['title']);
          patch({ title: e.target.value });
        }}
      />

      <Input
        label={t('gameSystem')}
        name="gameSystemName"
        value={values.gameSystemName}
        error={fieldErrors.gameSystem}
        onChange={(e) => {
          clearFor(['gameSystem']);
          patch({ gameSystemName: e.target.value });
        }}
      />
      {systems.length > 0 && (
        <ul className="text-sm border border-slate-200 dark:border-slate-700 rounded-lg divide-y divide-slate-200 dark:divide-slate-700">
          {systems.map((s) => (
            <li key={s.id}>
              <button
                type="button"
                className="w-full text-left px-3 py-2 text-slate-900 dark:text-white hover:bg-slate-50 dark:hover:bg-slate-800"
                onClick={() => patch({ gameSystemName: s.name })}
              >
                {s.name}
              </button>
            </li>
          ))}
        </ul>
      )}

      <RichTextEditor
        label={t('details')}
        value={values.description}
        onChange={(description) => patch({ description })}
        placeholder={t('detailsPlaceholder')}
      />

      <Select
        label={t('tableLanguage')}
        name="tableLanguage"
        value={values.language}
        error={fieldErrors.language}
        onChange={(e) => {
          clearFor(['language']);
          patch({ language: e.target.value as 'nl' | 'en' });
        }}
        options={[
          { value: 'nl', label: t('languageNl') },
          { value: 'en', label: t('languageEn') },
        ]}
      />

      <Input
        label={t('maxPlayers')}
        name="maxPlayers"
        type="number"
        min={1}
        max={effectiveMaxPlayersCap}
        required
        value={String(values.maxPlayers)}
        error={fieldErrors.maxPlayers}
        onChange={(e) => {
          clearFor(['maxPlayers', 'minPlayers']);
          const raw = Number(e.target.value);
          const capped = Math.min(Math.max(1, raw), effectiveMaxPlayersCap);
          let minPlayers = values.minPlayers;
          if (
            values.useMinPlayers &&
            minPlayers !== '' &&
            minPlayers > capped
          ) {
            minPlayers = capped;
          }
          patch({ maxPlayers: capped, minPlayers });
        }}
      />
      {roomTableMaxPlayers != null && (
        <p className="text-xs text-slate-500 dark:text-slate-400">
          {t('venueTableMaxPlayersHint', { max: roomTableMaxPlayers })}
        </p>
      )}

      <div className="space-y-2">
        <Checkbox
          label={t('useMinPlayers')}
          checked={values.useMinPlayers}
          onChange={(e) =>
            patch({
              useMinPlayers: e.target.checked,
              minPlayers: e.target.checked ? values.minPlayers || 2 : '',
            })
          }
        />
        {values.useMinPlayers && (
          <>
            <Input
              label={t('minPlayers')}
              name="minPlayers"
              type="number"
              min={1}
              max={values.maxPlayers}
              value={values.minPlayers === '' ? '' : String(values.minPlayers)}
              error={fieldErrors.minPlayers}
              onChange={(e) => {
                clearFor(['minPlayers']);
                if (e.target.value === '') {
                  patch({ minPlayers: '' });
                  return;
                }
                const raw = Number(e.target.value);
                const capped = Math.min(Math.max(1, raw), values.maxPlayers);
                patch({ minPlayers: capped });
              }}
            />
            <p className="text-xs text-slate-500 dark:text-slate-400">{t('minPlayersHint')}</p>
          </>
        )}
      </div>

      <div className="space-y-2">
        <Checkbox
          label={t('useAgeLimit')}
          checked={values.useAgeLimit}
          disabled={seriesMinRequired || seriesMaxRequired}
          onChange={(e) =>
            patch({
              useAgeLimit: e.target.checked,
              minAge: e.target.checked
                ? values.minAge ||
                  seriesAgeBounds.seriesMinAge ||
                  16
                : '',
            })
          }
        />
        {values.useAgeLimit && (
          <>
            <Input
              label={t('minAge')}
              name="minAge"
              type="number"
              min={seriesAgeBounds.seriesMinAge ?? 0}
              max={seriesAgeBounds.seriesMaxAge ?? 99}
              value={values.minAge === '' ? '' : String(values.minAge)}
              error={fieldErrors.minAge}
              onChange={(e) => {
                clearFor(['minAge', 'maxAge']);
                if (e.target.value === '') {
                  patch({ minAge: '' });
                  return;
                }
                const n = clampAgeInput(Number(e.target.value), 'min', seriesAgeBounds);
                patch({ minAge: n });
              }}
            />
            {seriesMinRequired && (
              <p className="text-xs text-slate-500 dark:text-slate-400">
                {t('seriesMinAgeFloor', { age: seriesAgeBounds.seriesMinAge ?? 0 })}
              </p>
            )}
            <Checkbox
              label={t('useMaxAge')}
              checked={values.useMaxAge}
              disabled={seriesMaxRequired}
              onChange={(e) =>
                patch({
                  useMaxAge: e.target.checked,
                  maxAge: e.target.checked
                    ? values.maxAge || seriesAgeBounds.seriesMaxAge || 99
                    : '',
                })
              }
            />
            {values.useMaxAge && (
              <Input
                label={t('maxAge')}
                name="maxAge"
                type="number"
                min={seriesAgeBounds.seriesMinAge ?? 0}
                max={seriesAgeBounds.seriesMaxAge ?? 99}
                value={values.maxAge === '' ? '' : String(values.maxAge)}
                error={fieldErrors.maxAge}
                onChange={(e) => {
                  clearFor(['maxAge', 'minAge']);
                  if (e.target.value === '') {
                    patch({ maxAge: '' });
                    return;
                  }
                  const n = clampAgeInput(Number(e.target.value), 'max', seriesAgeBounds);
                  patch({ maxAge: n });
                }}
              />
            )}
            {seriesMaxRequired && (
              <p className="text-xs text-slate-500 dark:text-slate-400">
                {t('seriesMaxAgeCeiling', { age: seriesAgeBounds.seriesMaxAge ?? 0 })}
              </p>
            )}
          </>
        )}
      </div>
    </div>
  );
}