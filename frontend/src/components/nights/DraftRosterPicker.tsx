'use client';

import { useEffect, useMemo, useState } from 'react';
import { useTranslations } from 'next-intl';
import { Button, Checkbox } from '@/components/ui';
import { nightsApi, type NightTablePlayer } from '@/lib/api/endpoints/nights';

interface DraftRosterPickerProps {
  organizationId: string;
  hostUserId: string;
  minAge?: number | null;
  value: string[];
  onChange: (userIds: string[]) => void;
  previousPlayerIds?: string[];
  showIncludePrevious?: boolean;
}

export function DraftRosterPicker({
  organizationId,
  hostUserId,
  minAge,
  value,
  onChange,
  previousPlayerIds = [],
  showIncludePrevious = false,
}: DraftRosterPickerProps) {
  const t = useTranslations('Nights');
  const [eligible, setEligible] = useState<NightTablePlayer[]>([]);
  const [loading, setLoading] = useState(false);

  const minAgeParam = minAge != null && minAge > 0 ? minAge : undefined;

  useEffect(() => {
    if (!organizationId) {
      setEligible([]);
      return;
    }
    setLoading(true);
    nightsApi
      .listEligiblePlayers(organizationId, minAgeParam)
      .then((res) => {
        if (res.data) setEligible(res.data);
        setLoading(false);
      });
  }, [organizationId, minAgeParam]);

  const selected = useMemo(() => new Set(value), [value]);

  const toggle = (userId: string) => {
    const next = new Set(selected);
    if (next.has(userId)) next.delete(userId);
    else next.add(userId);
    onChange([...next]);
  };

  const includePrevious = () => {
    const prev = new Set(value);
    for (const id of previousPlayerIds) {
      if (eligible.some((p) => p.user_id === id)) prev.add(id);
    }
    onChange([...prev]);
  };

  if (!organizationId) return null;

  return (
    <div className="space-y-2 border border-slate-200 dark:border-slate-700 rounded-lg p-3">
      <p className="text-sm font-medium text-slate-900 dark:text-white">{t('draftRoster')}</p>
      {showIncludePrevious && previousPlayerIds.length > 0 && (
        <Button type="button" variant="secondary" size="sm" onClick={includePrevious}>
          {t('includePreviousPlayers')}
        </Button>
      )}
      {loading ? (
        <p className="text-sm text-slate-500">{t('loadingRoster')}</p>
      ) : eligible.length === 0 ? (
        <p className="text-sm text-slate-500">{t('noEligiblePlayers')}</p>
      ) : (
        <ul className="max-h-48 overflow-y-auto space-y-1">
          {eligible.map((p) => (
            <li key={p.user_id}>
              <Checkbox
                label={p.display_name}
                checked={selected.has(p.user_id)}
                onChange={() => toggle(p.user_id)}
              />
            </li>
          ))}
        </ul>
      )}
      <p className="text-xs text-slate-500">{t('draftRosterHint')}</p>
    </div>
  );
}