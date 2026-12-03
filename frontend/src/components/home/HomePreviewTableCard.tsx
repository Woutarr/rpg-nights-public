'use client';

import { useLocale, useTranslations } from 'next-intl';
import { Link } from '@/i18n/routing';
import { Badge, Card } from '@/components/ui';
import type { HomePreviewTable } from '@/lib/api/endpoints/organizations';
import { formatDate, formatTime } from '@/lib/utils';

interface HomePreviewTableCardProps {
  table: HomePreviewTable;
  orgSlug: string;
  orgTimezone: string;
  previewOnly?: boolean;
}

export function HomePreviewTableCard({
  table,
  orgSlug,
  orgTimezone,
  previewOnly = false,
}: HomePreviewTableCardProps) {
  const locale = useLocale();
  const t = useTranslations('Nights');
  const tTable = useTranslations('NightTable');
  const tHome = useTranslations('Home');

  const available = (table.max_players ?? 0) - table.confirmed_count;
  const isFull = available <= 0;
  const when =
    table.occurrence_starts_at &&
    `${formatDate(table.occurrence_starts_at, locale, orgTimezone)} · ${formatTime(
      table.occurrence_starts_at,
      locale,
      orgTimezone
    )}`;

  const inner = (
    <Card variant={previewOnly ? 'default' : 'interactive'} className="h-full flex flex-col">
      <Card.Content className="space-y-3 flex-1 flex flex-col">
        <div className="flex items-start justify-between gap-2">
          <h3 className="font-semibold text-slate-900 dark:text-white line-clamp-2">{table.title}</h3>
          <Badge variant={isFull ? 'secondary' : 'success'} size="sm">
            {isFull ? tTable('full') : tTable('seatsAvailable', { count: Math.max(0, available) })}
          </Badge>
        </div>
        {when ? (
          <p className="text-sm text-slate-600 dark:text-slate-400">{when}</p>
        ) : null}
        {table.game_system_name ? (
          <div className="flex items-center gap-2 text-sm text-slate-600 dark:text-slate-400">
            {table.cover_image_url ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={table.cover_image_url} alt="" className="h-10 w-10 shrink-0 object-contain" />
            ) : (
              <span aria-hidden>🎲</span>
            )}
            <span>{table.game_system_name}</span>
          </div>
        ) : null}
        {table.venue_path ? (
          <p className="text-sm text-slate-600 dark:text-slate-400">📍 {table.venue_path}</p>
        ) : null}
        {table.description_excerpt ? (
          <p className="text-sm text-slate-600 dark:text-slate-400 line-clamp-2">{table.description_excerpt}</p>
        ) : null}
        <p className="text-sm text-slate-600 dark:text-slate-400">
          {table.min_players != null && table.min_players > 0
            ? t('seatsRange', {
                min: table.min_players,
                confirmed: table.confirmed_count,
                max: table.max_players ?? 0,
              })
            : t('seats', {
                confirmed: table.confirmed_count,
                max: table.max_players ?? 0,
              })}
        </p>
        <div className="flex flex-wrap gap-2 pt-2 border-t border-slate-200 dark:border-slate-700 mt-auto">
          {table.min_age != null && table.min_age > 0 ? (
            <Badge size="sm">{tTable('minAge', { age: table.min_age })}</Badge>
          ) : null}
          {previewOnly ? (
            <span className="text-xs text-slate-500 dark:text-slate-400 ml-auto">{tHome('previewLoginHint')}</span>
          ) : null}
        </div>
      </Card.Content>
    </Card>
  );

  if (previewOnly) {
    return <div className="h-full">{inner}</div>;
  }

  return (
    <Link href={`/${orgSlug}/nights/tables/${table.id}`} className="block h-full">
      {inner}
    </Link>
  );
}