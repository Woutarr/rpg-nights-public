'use client';

import { useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { Checkbox, Input, Select } from '@/components/ui';
import { nightsApi, GameSystem } from '@/lib/api';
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
  description: string;
}

interface NightTableFormFieldsProps {
  values: NightTableFormValues;
  onChange: (values: NightTableFormValues) => void;
}

export function NightTableFormFields({ values, onChange }: NightTableFormFieldsProps) {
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

  const patch = (partial: Partial<NightTableFormValues>) => {
    onChange({ ...values, ...partial });
  };

  return (
    <div className="space-y-4">
      <Input
        label="Title"
        value={values.title}
        onChange={(e) => patch({ title: e.target.value })}
      />

      <Input
        label={t('gameSystem')}
        value={values.gameSystemName}
        onChange={(e) => patch({ gameSystemName: e.target.value })}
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
        value={values.language}
        onChange={(e) => patch({ language: e.target.value as 'nl' | 'en' })}
        options={[
          { value: 'nl', label: t('languageNl') },
          { value: 'en', label: t('languageEn') },
        ]}
      />

      <Input
        label={t('maxPlayers')}
        type="number"
        min={1}
        max={20}
        required
        value={String(values.maxPlayers)}
        onChange={(e) => patch({ maxPlayers: Number(e.target.value) })}
      />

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
              type="number"
              min={1}
              max={20}
              value={values.minPlayers === '' ? '' : String(values.minPlayers)}
              onChange={(e) =>
                patch({ minPlayers: e.target.value === '' ? '' : Number(e.target.value) })
              }
            />
            <p className="text-xs text-slate-500 dark:text-slate-400">{t('minPlayersHint')}</p>
          </>
        )}
      </div>

      <div className="space-y-2">
        <Checkbox
          label={t('useAgeLimit')}
          checked={values.useAgeLimit}
          onChange={(e) =>
            patch({
              useAgeLimit: e.target.checked,
              minAge: e.target.checked ? values.minAge || 16 : '',
            })
          }
        />
        {values.useAgeLimit && (
          <Input
            label={t('minAge')}
            type="number"
            value={values.minAge === '' ? '' : String(values.minAge)}
            onChange={(e) =>
              patch({ minAge: e.target.value === '' ? '' : Number(e.target.value) })
            }
          />
        )}
      </div>
    </div>
  );
}