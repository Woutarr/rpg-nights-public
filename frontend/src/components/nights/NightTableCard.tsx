'use client';

import { useTranslations } from 'next-intl';
import { Link } from '@/i18n/routing';
import { Card, Badge } from '@/components/ui';
import type { NightTable } from '@/lib/api/endpoints/nights';
import { scopedPath } from '@/lib/orgPaths';
import { htmlToPlainExcerpt } from './richTextUtils';

interface NightTableCardProps {
  table: NightTable;
  locale?: string;
  currentUserId?: string | null;
  isAuthenticated?: boolean;
  orgSlug?: string;
}

export function NightTableCard({
  table,
  currentUserId,
  isAuthenticated,
  orgSlug,
}: NightTableCardProps) {
  const t = useTranslations('Nights');
  const tTable = useTranslations('NightTable');

  const isHost = currentUserId && table.created_by_user_id === currentUserId;
  const available = (table.max_players ?? 0) - table.confirmed_count;
  const isFull = available <= 0;
  const descriptionPreview =
    table.description && htmlToPlainExcerpt(table.description, 120);

  const href = scopedPath(orgSlug, `/nights/tables/${table.id}`);

  return (
    <Link
      href={href}
      aria-label={table.title}
      className="flex flex-col rounded-lg focus:outline-none focus-visible:ring-2 focus-visible:ring-ludis-primary"
    >
      <Card variant="interactive" className="flex h-full flex-1 flex-col">
        <Card.Content className="flex flex-1 flex-col gap-3">
          <div className="space-y-3">
            <div className="flex items-start justify-between gap-2">
              <div className="flex-1 min-w-0">
                <span className="font-semibold text-slate-900 dark:text-white line-clamp-2">
                  {table.title}
                </span>
                {isHost && (
                  <Badge size="sm" variant="info" className="mt-1">
                    {tTable('youAreHost')}
                  </Badge>
                )}
              </div>
              <Badge variant={isFull ? 'secondary' : 'success'}>
                {isFull
                  ? tTable('full')
                  : tTable('seatsAvailable', { count: available })}
              </Badge>
            </div>

            {table.game_system_name && (
              <div className="flex items-center gap-2 text-sm text-slate-600 dark:text-slate-400">
                {table.cover_image_url ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={table.cover_image_url}
                    alt=""
                    className="h-12 w-12 shrink-0 object-contain"
                  />
                ) : (
                  <span aria-hidden>🎲</span>
                )}
                <span>{table.game_system_name}</span>
              </div>
            )}

            {table.venue_path && (
              <p className="text-sm text-slate-600 dark:text-slate-400">
                📍 {table.venue_path}
              </p>
            )}

            {descriptionPreview && (
              <p className="text-sm text-slate-600 dark:text-slate-400 line-clamp-2">
                {descriptionPreview}
              </p>
            )}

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
              {table.waitlist_count > 0 &&
                ` · ${tTable('waitlistCount', { count: table.waitlist_count })}`}
            </p>

            {isAuthenticated && table.host && (
              <p className="text-sm text-slate-700 dark:text-slate-300">
                <span className="font-medium">{tTable('gm')}:</span> {table.host.display_name}
              </p>
            )}

            {isAuthenticated && table.confirmed_players && table.confirmed_players.length > 0 && (
              <p className="text-sm text-slate-700 dark:text-slate-300">
                <span className="font-medium">{tTable('players')}:</span>{' '}
                {table.confirmed_players.map((p) => p.display_name).join(', ')}
              </p>
            )}

            {isAuthenticated &&
              table.waitlist_players &&
              table.waitlist_players.length > 0 && (
                <p className="text-sm text-slate-600 dark:text-slate-400">
                  <span className="font-medium">{tTable('waitlistPlayers')}:</span>{' '}
                  {table.waitlist_players.map((p) => p.display_name).join(', ')}
                </p>
              )}
          </div>

          <div className="mt-auto flex flex-wrap gap-2 border-t border-slate-200 pt-2 dark:border-slate-700">
            <Badge size="sm">{(table.language ?? '').toUpperCase()}</Badge>
            {table.min_age != null && table.min_age > 0 && (
              <Badge size="sm">{tTable('minAge', { age: table.min_age })}</Badge>
            )}
          </div>
        </Card.Content>
      </Card>
    </Link>
  );
}