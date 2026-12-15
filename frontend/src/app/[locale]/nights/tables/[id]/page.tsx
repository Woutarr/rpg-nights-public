'use client';

import { useCallback, useEffect, useState } from 'react';
import { useParams } from 'next/navigation';
import { useTranslations, useLocale } from 'next-intl';
import { Link, useRouter } from '@/i18n/routing';
import { Button, Card, Badge } from '@/components/ui';
import { nightsApi, NightTable, NightBooking } from '@/lib/api';
import { formatDate, formatTime } from '@/lib/utils';
import { useAuth } from '@/contexts/AuthContext';
import { useToast } from '@/contexts/ToastContext';
import { NightBookingButton } from '@/components/nights/NightBookingButton';
import { RichTextContent } from '@/components/nights/RichTextContent';
import { useOptionalOrg } from '@/contexts/OrgContext';
import { scopedPath } from '@/lib/orgPaths';
import { SessionDiscussionPanel } from '@/components/nights/SessionDiscussionPanel';
import { UserAvatar } from '@/components/ui/UserAvatar';
import { usePageTitle } from '@/components/layout/DocumentTitle';

export default function NightTableDetailPage() {
  const params = useParams();
  const tableId = params.id as string;
  const t = useTranslations('NightTable');
  const tn = useTranslations('Nights');
  const locale = useLocale();
  const { isAuthenticated, isLoading: authLoading, user } = useAuth();
  const { showSuccess, showError } = useToast();
  const router = useRouter();
  const org = useOptionalOrg();
  const orgSlug = org?.slug;
  const scoped = (path: string) => scopedPath(orgSlug, path);

  useEffect(() => {
    if (authLoading) return;
    if (!isAuthenticated) {
      router.replace(orgSlug ? `/${orgSlug}/auth/login` : '/auth/login');
    }
  }, [authLoading, isAuthenticated, orgSlug, router]);

  const [table, setTable] = useState<NightTable | null>(null);
  const [userBooking, setUserBooking] = useState<NightBooking | null>(null);
  const [loading, setLoading] = useState(true);
  const [bookingLoading, setBookingLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<'details' | 'discussion'>('details');

  const fetchTable = useCallback(async () => {
    if (!isAuthenticated) return;
    setLoading(true);
    const [tableRes, bookingRes] = await Promise.all([
      nightsApi.getTable(tableId),
      nightsApi.getMyBooking(tableId),
    ]);
    if (tableRes.data) {
      setTable(tableRes.data);
    } else {
      setError(tableRes.error?.message ?? 'Not found');
    }
    setUserBooking(bookingRes.data ?? null);
    setLoading(false);
  }, [tableId, isAuthenticated]);

  useEffect(() => {
    if (isAuthenticated) fetchTable();
  }, [fetchTable, isAuthenticated]);

  usePageTitle(table?.title);

  if (authLoading || !isAuthenticated) return null;

  const handleBook = async () => {
    if (!table) return;
    setBookingLoading(true);
    const res = await nightsApi.bookTable(table.id);
    if (res.error) {
      showError(res.error.message);
    } else {
      showSuccess(t('bookSeat'));
      await fetchTable();
    }
    setBookingLoading(false);
  };

  const handleCancel = async () => {
    if (!userBooking) return;
    setBookingLoading(true);
    const res = await nightsApi.cancelBooking(userBooking.id);
    if (res.error) {
      showError(res.error.message);
    } else {
      await fetchTable();
    }
    setBookingLoading(false);
  };


  if (loading) {
    return <p className="text-slate-600 dark:text-slate-300">…</p>;
  }

  if (!table || error) {
    return (
      <div className="max-w-2xl mx-auto space-y-4">
        <p className="text-red-600">{error ?? 'Not found'}</p>
        <Link href={scoped('/nights')}>
          <Button variant="secondary">{t('backToNights')}</Button>
        </Link>
      </div>
    );
  }

  const isHost = user?.id === table.created_by_user_id;
  const isCoGm = table.co_gms?.some(
    (c) => c.user_id === user?.id && c.status === 'ACCEPTED'
  );
  const canUseDiscussion =
    userBooking?.status === 'CONFIRMED' || isHost || isCoGm;
  const acceptedCoGms = table.co_gms?.filter((c) => c.status === 'ACCEPTED') ?? [];
  const canCancel =
    isHost &&
    (table.status === 'DRAFT' || table.status === 'PUBLISHED');

  const handleCancelTable = async () => {
    if (!window.confirm(t('confirmCancelTable'))) return;
    const res = await nightsApi.cancelTable(table.id);
    if (res.error) {
      showError(res.error.message);
      return;
    }
    showSuccess(t('tableCancelled'));
    router.push(scoped('/nights'));
  };

  return (
    <div className="max-w-2xl mx-auto space-y-6">
      <Link href={scoped('/nights')} className="text-sm text-slate-600 dark:text-slate-400 hover:underline">
        ← {t('backToNights')}
      </Link>

      {canUseDiscussion && (
        <div className="flex gap-2 border-b border-slate-200 dark:border-slate-700">
          <button
            type="button"
            className={`px-3 py-2 text-sm ${activeTab === 'details' ? 'font-semibold border-b-2 border-primary' : ''}`}
            onClick={() => setActiveTab('details')}
          >
            {t('title')}
          </button>
          <button
            type="button"
            className={`px-3 py-2 text-sm ${activeTab === 'discussion' ? 'font-semibold border-b-2 border-primary' : ''}`}
            onClick={() => setActiveTab('discussion')}
          >
            {tn('discussionTab')}
          </button>
        </div>
      )}

      {activeTab === 'discussion' && canUseDiscussion ? (
        <Card className="p-6">
          <SessionDiscussionPanel nightTableId={table.id} />
        </Card>
      ) : (
      <Card className="p-6 space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">{table.title}</h1>
          <div className="flex flex-wrap gap-2">
            {(isHost || isCoGm) &&
              (table.status === 'DRAFT' || table.status === 'PUBLISHED') && (
              <Link href={scoped(`/nights/tables/${table.id}/edit`)}>
                <Button variant="secondary" size="sm">
                  {t('editTable')}
                </Button>
              </Link>
            )}
            {canCancel && (
              <Button variant="secondary" size="sm" onClick={handleCancelTable}>
                {t('cancelTable')}
              </Button>
            )}
          </div>
        </div>

        {table.game_system_name && (
          <div className="flex items-center gap-2 text-slate-600 dark:text-slate-300">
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
          <p className="text-sm text-slate-600 dark:text-slate-400">📍 {table.venue_path}</p>
        )}

        {table.description && (
          <div className="space-y-1">
            <h2 className="text-sm font-medium text-slate-700 dark:text-slate-300">
              {t('details')}
            </h2>
            <RichTextContent html={table.description} />
          </div>
        )}

        {table.occurrence_starts_at && (
          <div className="text-sm text-slate-600 dark:text-slate-400 space-y-1">
            <p>
              📅 {formatDate(table.occurrence_starts_at, locale, table.organization_timezone)} ·{' '}
              {formatTime(table.occurrence_starts_at, locale, table.organization_timezone)}
              {table.occurrence_ends_at &&
                ` – ${formatTime(table.occurrence_ends_at, locale, table.organization_timezone)}`}
            </p>
          </div>
        )}

        <div className="flex flex-wrap gap-2">
          {table.language && <Badge>{table.language.toUpperCase()}</Badge>}
          {table.min_age != null && table.min_age > 0 && (
            <Badge>{t('minAge', { age: table.min_age })}</Badge>
          )}
          {table.max_age != null && (
            <Badge>{tn('maxAge')}: {table.max_age}</Badge>
          )}
          {table.min_players != null && table.min_players > 0 && (
            <Badge variant="default">
              {tn('minPlayers')}: {table.min_players}
            </Badge>
          )}
          {table.max_players != null && (
            <Badge variant="default">
              {table.confirmed_count}/{table.max_players}
            </Badge>
          )}
        </div>

        {isAuthenticated && table.host && (
          <div className="text-sm space-y-2 border-t border-slate-200 dark:border-slate-700 pt-4">
            <p className="flex flex-wrap items-center gap-2">
              <span className="font-medium text-slate-800 dark:text-slate-200">{t('gm')}:</span>
              <UserAvatar
                src={table.host.avatar_url}
                name={table.host.display_name}
                size={24}
              />
              <span>{table.host.display_name}</span>
              {acceptedCoGms.map((c) => (
                <span key={c.user_id} className="inline-flex items-center gap-1">
                  <span className="text-slate-500">+</span>
                  <UserAvatar src={c.avatar_url} name={c.display_name} size={24} />
                  <span>{c.display_name}</span>
                </span>
              ))}
            </p>
            <div>
              <span className="font-medium text-slate-800 dark:text-slate-200">
                {t('players')}:
              </span>{' '}
              {table.confirmed_players && table.confirmed_players.length > 0 ? (
                table.confirmed_players.map((p) => p.display_name).join(', ')
              ) : (
                <span className="text-slate-500">{t('noPlayersYet')}</span>
              )}
            </div>
            {table.waitlist_players && table.waitlist_players.length > 0 && (
              <p>
                <span className="font-medium text-slate-800 dark:text-slate-200">
                  {t('waitlistPlayers')}:
                </span>{' '}
                {table.waitlist_players.map((p) => p.display_name).join(', ')}
              </p>
            )}
          </div>
        )}

        <NightBookingButton
          table={table}
          userBooking={userBooking}
          isAuthenticated={isAuthenticated}
          onBook={handleBook}
          onCancelBooking={handleCancel}
          isLoading={bookingLoading}
          currentUserId={user?.id}
        />
      </Card>
      )}
    </div>
  );
}
