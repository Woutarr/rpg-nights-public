'use client';

import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useTranslations } from 'next-intl';
import { useAuth } from '@/contexts/AuthContext';
import { useRouter } from '@/i18n/routing';
import { Button, Card, Input, Select } from '@/components/ui';
import { nightsApi, GameSystemAdmin } from '@/lib/api';
import { AdminPageHeader } from '@/components/admin/AdminPageHeader';
import { FilterBar, FilterField } from '@/components/admin/FilterBar';
import { downloadCsvRows } from '@/lib/csv';
import { filterRowsBySearch, sortRows } from '@/lib/clientList';

function isUploadedMediaUrl(url: string | null | undefined): boolean {
  return Boolean(url?.includes('/api/v1/media/'));
}

export default function AdminGameSystemsPage() {
  const t = useTranslations('SuperAdmin');
  const tGs = useTranslations('SuperAdmin.gameSystemsPage');
  const { user, isLoading: authLoading } = useAuth();
  const router = useRouter();
  const isSuperAdmin = user?.global_role === 'SUPER_ADMIN';

  const [systems, setSystems] = useState<GameSystemAdmin[]>([]);
  const [urlDrafts, setUrlDrafts] = useState<Record<string, string>>({});
  const [sourceId, setSourceId] = useState('');
  const [targetId, setTargetId] = useState('');
  const [uploadingId, setUploadingId] = useState<string | null>(null);
  const [search, setSearch] = useState('');
  const [sort, setSort] = useState('name');
  const [proposalFilter, setProposalFilter] = useState<'all' | 'suggestions'>('all');
  const fileRefs = useRef<Record<string, HTMLInputElement | null>>({});

  const load = useCallback(
    () =>
      nightsApi.listAllGameSystems().then((r) => {
        if (!r.data) return;
        setSystems(r.data);
        setUrlDrafts(
          Object.fromEntries(
            r.data.map((s) => [s.id, s.image_external_url ?? ''])
          )
        );
      }),
    []
  );

  useEffect(() => {
    if (!authLoading && user && !isSuperAdmin) {
      router.push('/admin');
    }
  }, [authLoading, user, isSuperAdmin, router]);

  useEffect(() => {
    if (isSuperAdmin) {
      void load();
    }
  }, [isSuperAdmin, load]);

  const visibleSystems = useMemo(() => {
    let filtered = filterRowsBySearch(systems, search, (s) => s.name);
    if (proposalFilter === 'suggestions') {
      filtered = filtered.filter(
        (s) => (s.pending_image_proposals?.length ?? 0) > 0
      );
    }
    return sortRows(filtered, sort, (s, key) => (key === 'name' ? s.name : s.name));
  }, [systems, search, sort, proposalFilter]);

  if (authLoading || !isSuperAdmin) {
    return null;
  }

  const systemOptions = systems.map((s) => ({ value: s.id, label: s.name }));

  const merge = async () => {
    if (!sourceId || !targetId) return;
    await nightsApi.mergeGameSystems(sourceId, targetId);
    setSourceId('');
    setTargetId('');
    void load();
  };

  const onFileChosen = async (systemId: string, file: File | undefined) => {
    if (!file) return;
    setUploadingId(systemId);
    try {
      await nightsApi.uploadGameSystemImage(systemId, file);
      await load();
    } finally {
      setUploadingId(null);
    }
  };

  const removeUpload = async (systemId: string) => {
    setUploadingId(systemId);
    try {
      await nightsApi.deleteGameSystemImage(systemId);
      await load();
    } finally {
      setUploadingId(null);
    }
  };

  const saveUrl = async (systemId: string) => {
    setUploadingId(systemId);
    try {
      const trimmed = (urlDrafts[systemId] ?? '').trim();
      await nightsApi.setGameSystemImageUrl(systemId, trimmed || null);
      await load();
    } finally {
      setUploadingId(null);
    }
  };

  const clearUrl = async (systemId: string) => {
    setUrlDrafts((prev) => ({ ...prev, [systemId]: '' }));
    setUploadingId(systemId);
    try {
      await nightsApi.setGameSystemImageUrl(systemId, null);
      await load();
    } finally {
      setUploadingId(null);
    }
  };

  const acceptProposal = async (proposalId: string, systemId: string) => {
    setUploadingId(systemId);
    try {
      await nightsApi.acceptGameSystemImageProposal(proposalId);
      await load();
    } finally {
      setUploadingId(null);
    }
  };

  const dismissProposal = async (proposalId: string, systemId: string) => {
    setUploadingId(systemId);
    try {
      await nightsApi.dismissGameSystemImageProposal(proposalId);
      await load();
    } finally {
      setUploadingId(null);
    }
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
        <Button onClick={() => void merge()}>Merge into target</Button>
      </Card>

      <Card className="p-4 space-y-3">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <FilterBar className="flex-1 min-w-0">
            <FilterField size="search">
              <Input
                label={tGs('search')}
                placeholder={tGs('searchPlaceholder')}
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </FilterField>
            <FilterField size="select">
              <Select
                label={tGs('sortLabel')}
                value={sort}
                onChange={(e) => setSort(e.target.value)}
                options={[
                  { value: 'name', label: tGs('sortNameAsc') },
                  { value: '-name', label: tGs('sortNameDesc') },
                ]}
              />
            </FilterField>
            <FilterField size="select">
              <Select
                label={tGs('filterLabel')}
                value={proposalFilter}
                onChange={(e) =>
                  setProposalFilter(e.target.value as 'all' | 'suggestions')
                }
                options={[
                  { value: 'all', label: tGs('filterAll') },
                  { value: 'suggestions', label: tGs('filterWithSuggestions') },
                ]}
              />
            </FilterField>
          </FilterBar>
          <div className="flex gap-2 items-center shrink-0">
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={() =>
                downloadCsvRows(
                  ['name', 'image_url'],
                  visibleSystems.map((s) => [s.name, s.image_url ?? '']),
                  'game-systems.csv'
                )
              }
            >
              {tGs('downloadCsv')}
            </Button>
          </div>
        </div>
      </Card>

      <ul className="space-y-4">
        {visibleSystems.map((s) => {
          const busy = uploadingId === s.id;
          const hasUpload = isUploadedMediaUrl(s.image_url);
          return (
            <li
              key={s.id}
              className="rounded-lg border border-slate-200 dark:border-slate-700 p-4 text-sm text-slate-700 dark:text-slate-200 space-y-3"
            >
              <div className="flex flex-wrap items-center gap-4">
                {s.image_url ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={s.image_url}
                    alt=""
                    className="h-10 w-10 shrink-0 object-contain"
                  />
                ) : (
                  <span
                    className="flex h-10 w-10 shrink-0 items-center justify-center rounded bg-slate-100 text-xs text-slate-500 dark:bg-slate-800"
                    aria-hidden
                  >
                    —
                  </span>
                )}
                <span className="min-w-[12rem] flex-1 font-medium">{s.name}</span>
                <input
                  ref={(el) => {
                    fileRefs.current[s.id] = el;
                  }}
                  type="file"
                  accept="image/png,image/jpeg,image/webp"
                  className="hidden"
                  onChange={(e) => {
                    const file = e.target.files?.[0];
                    void onFileChosen(s.id, file);
                    e.target.value = '';
                  }}
                />
                <Button
                  type="button"
                  size="sm"
                  disabled={busy}
                  onClick={() => fileRefs.current[s.id]?.click()}
                >
                  {hasUpload ? tGs('replace') : tGs('upload')}
                </Button>
                {hasUpload ? (
                  <Button
                    type="button"
                    size="sm"
                    variant="ghost"
                    disabled={busy}
                    onClick={() => void removeUpload(s.id)}
                  >
                    {tGs('remove')}
                  </Button>
                ) : null}
              </div>

              <div className="space-y-2">
                <Input
                  label={tGs('imageUrlLabel')}
                  value={urlDrafts[s.id] ?? ''}
                  disabled={busy}
                  onChange={(e) =>
                    setUrlDrafts((prev) => ({ ...prev, [s.id]: e.target.value }))
                  }
                  placeholder="https://… or /game-systems/tile.png"
                />
                <p className="text-xs text-slate-500 dark:text-slate-400">{tGs('imageUrlHint')}</p>
                <div className="flex flex-wrap gap-2">
                  <Button type="button" size="sm" disabled={busy} onClick={() => void saveUrl(s.id)}>
                    {tGs('saveUrl')}
                  </Button>
                  {s.image_external_url ? (
                    <Button
                      type="button"
                      size="sm"
                      variant="ghost"
                      disabled={busy}
                      onClick={() => void clearUrl(s.id)}
                    >
                      {tGs('clearUrl')}
                    </Button>
                  ) : null}
                </div>
              </div>

              {(s.pending_image_proposals?.length ?? 0) > 0 ? (
                <div className="space-y-2 border-t border-slate-200 dark:border-slate-700 pt-3">
                  <p className="text-xs font-medium text-slate-600 dark:text-slate-400">
                    {tGs('pendingSuggestions')}
                  </p>
                  <ul className="space-y-2">
                    {s.pending_image_proposals!.map((proposal) => (
                      <li
                        key={proposal.id}
                        className="flex flex-wrap items-center gap-3 rounded-md bg-slate-50 dark:bg-slate-800/50 p-2"
                      >
                        {proposal.image_url ? (
                          // eslint-disable-next-line @next/next/no-img-element
                          <img
                            src={proposal.image_url}
                            alt=""
                            className="h-10 w-10 shrink-0 object-contain rounded border border-slate-200 dark:border-slate-600"
                          />
                        ) : (
                          <span
                            className="flex h-10 w-10 shrink-0 items-center justify-center text-xs text-slate-500"
                            aria-hidden
                          >
                            —
                          </span>
                        )}
                        <span className="text-xs text-slate-600 dark:text-slate-300 min-w-0 flex-1">
                          {tGs('suggestionFrom', {
                            name: proposal.submitted_by_display_name,
                          })}
                        </span>
                        <Button
                          type="button"
                          size="sm"
                          disabled={busy}
                          onClick={() => void acceptProposal(proposal.id, s.id)}
                        >
                          {tGs('acceptSuggestion')}
                        </Button>
                        <Button
                          type="button"
                          size="sm"
                          variant="ghost"
                          disabled={busy}
                          onClick={() => void dismissProposal(proposal.id, s.id)}
                        >
                          {tGs('dismissSuggestion')}
                        </Button>
                      </li>
                    ))}
                  </ul>
                </div>
              ) : null}
            </li>
          );
        })}
      </ul>
    </div>
  );
}