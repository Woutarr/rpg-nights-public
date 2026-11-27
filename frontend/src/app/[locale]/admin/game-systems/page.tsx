'use client';

import { useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { Button, Card, Select } from '@/components/ui';
import { nightsApi, GameSystem } from '@/lib/api';
import { AdminPageHeader } from '@/components/admin/AdminPageHeader';

export default function AdminGameSystemsPage() {
  const t = useTranslations('SuperAdmin');
  const [systems, setSystems] = useState<GameSystem[]>([]);
  const [sourceId, setSourceId] = useState('');
  const [targetId, setTargetId] = useState('');

  const load = () =>
    nightsApi.listAllGameSystems().then((r) => r.data && setSystems(r.data));

  useEffect(() => {
    load();
  }, []);

  const systemOptions = systems.map((s) => ({ value: s.id, label: s.name }));

  const merge = async () => {
    if (!sourceId || !targetId) return;
    await nightsApi.mergeGameSystems(sourceId, targetId);
    setSourceId('');
    setTargetId('');
    load();
  };

  return (
    <div className="space-y-4">
      <AdminPageHeader title={t('gameSystems')} />
      <Card className="p-4 space-y-3">
        <h3 className="font-medium text-slate-900 dark:text-white">Merge systems</h3>
        <Select
          label="Source"
          value={sourceId}
          onChange={(e) => setSourceId(e.target.value)}
          options={systemOptions}
          placeholder="Source"
        />
        <Select
          label="Target"
          value={targetId}
          onChange={(e) => setTargetId(e.target.value)}
          options={systemOptions}
          placeholder="Target"
        />
        <Button onClick={merge}>Merge into target</Button>
      </Card>

      <ul className="text-sm space-y-1 text-slate-600 dark:text-slate-300">
        {systems.map((s) => (
          <li key={s.id}>{s.name}</li>
        ))}
      </ul>
    </div>
  );
}
