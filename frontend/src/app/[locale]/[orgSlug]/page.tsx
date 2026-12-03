'use client';

import { useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { Link } from '@/i18n/routing';
import { Button, Card } from '@/components/ui';
import { useOrg } from '@/contexts/OrgContext';
import { useAuth } from '@/contexts/AuthContext';
import { OpenSeatDigestPanel } from '@/components/messaging/OpenSeatDigestPanel';
import { nightsApi, NightOccurrence } from '@/lib/api';
import { organizationsApi } from '@/lib/api/endpoints/organizations';
import { formatDate, formatTime } from '@/lib/utils';
import { useLocale } from 'next-intl';
import { isSuperAdmin } from '@/lib/auth/roles';

export default function OrgLandingPage() {
  const org = useOrg();
  const t = useTranslations('Org');
  const tc = useTranslations('Common');
  const locale = useLocale();
  const { isAuthenticated, isLoading, user, orgMemberships } = useAuth();
  const superAdmin = isSuperAdmin(user);
  const canManageMessaging =
    superAdmin ||
    orgMemberships.some(
      (m) => m.organization_id === org.id && m.role === 'ADMIN'
    );
  const [occurrences, setOccurrences] = useState<NightOccurrence[]>([]);
  const [joinStatus, setJoinStatus] = useState<'idle' | 'loading' | 'done' | 'error'>('idle');

  useEffect(() => {
    if (!isAuthenticated || superAdmin) return;
    nightsApi.listOpenOccurrences(org.id).then((res) => {
      if (res.data) setOccurrences(res.data.slice(0, 3));
    });
  }, [org.id, isAuthenticated, superAdmin]);

  const handleJoin = async () => {
    setJoinStatus('loading');
    const res = await organizationsApi.joinBySlug(org.slug);
    if (res.error) {
      setJoinStatus('error');
      return;
    }
    setJoinStatus('done');
  };

  return (
    <div className="max-w-3xl mx-auto space-y-8">
      <div className="space-y-2">
        <p className="text-sm text-slate-500 dark:text-slate-400">{t('welcome')}</p>
        <h1 className="text-3xl font-bold text-slate-900 dark:text-white">{org.name}</h1>
        <p className="text-slate-600 dark:text-slate-300">{t('landingDescription')}</p>
      </div>

      <MotionHeroActions
        isAuthenticated={isAuthenticated}
        isLoading={isLoading}
        isSuperAdmin={superAdmin}
        joinStatus={joinStatus}
        onJoin={handleJoin}
        orgSlug={org.slug}
        t={t}
        tc={tc}
      />

      {isAuthenticated && !superAdmin ? (
        <Card className="p-4 space-y-3">
          <h2 className="text-lg font-semibold text-slate-900 dark:text-white">
            {t('upcomingNights')}
          </h2>
          {occurrences.length === 0 ? (
            <p className="text-slate-600 dark:text-slate-300">{t('noUpcoming')}</p>
          ) : (
            <ul className="space-y-2">
              {occurrences.map((o) => (
                <li key={o.id} className="text-sm text-slate-700 dark:text-slate-300">
                  {formatDate(o.starts_at, locale, org.timezone)} ·{' '}
                  {formatTime(o.starts_at, locale, org.timezone)}
                </li>
              ))}
            </ul>
          )}
          <Link href={`/${org.slug}/nights`}>
            <Button variant="secondary">{tc('clubNights')}</Button>
          </Link>
        </Card>
      ) : null}

      {isAuthenticated && canManageMessaging && (
        <div className="space-y-4">
          <Link href="/admin/messaging">
            <Button variant="secondary">{t('messagingSettings')}</Button>
          </Link>
          <OpenSeatDigestPanel organizationId={org.id} />
        </div>
      )}
    </div>
  );
}

function MotionHeroActions({
  isAuthenticated,
  isLoading,
  isSuperAdmin,
  joinStatus,
  onJoin,
  orgSlug,
  t,
  tc,
}: {
  isAuthenticated: boolean;
  isLoading: boolean;
  isSuperAdmin: boolean;
  joinStatus: string;
  onJoin: () => void;
  orgSlug: string;
  t: (key: string) => string;
  tc: (key: string) => string;
}) {
  if (isLoading) {
    return <p className="text-slate-600 dark:text-slate-300">{tc('loading')}</p>;
  }

  if (isAuthenticated) {
    if (isSuperAdmin) {
      return (
        <Link href="/admin">
          <Button>Admin</Button>
        </Link>
      );
    }
    return (
      <div className="flex flex-wrap gap-3">
        <Link href={`/${orgSlug}/nights`}>
          <Button>{tc('clubNights')}</Button>
        </Link>
        <Button
          variant="secondary"
          onClick={onJoin}
          disabled={joinStatus === 'loading' || joinStatus === 'done'}
        >
          {joinStatus === 'done' ? t('joined') : t('joinOrg')}
        </Button>
        {joinStatus === 'error' && (
          <p className="text-sm text-red-600 dark:text-red-400 w-full">{t('joinError')}</p>
        )}
      </div>
    );
  }

  return (
    <div className="flex flex-wrap gap-3">
      <Link href={`/${orgSlug}/auth/register`}>
        <Button>{tc('register')}</Button>
      </Link>
      <Link href={`/${orgSlug}/auth/login`}>
        <Button variant="secondary">{tc('login')}</Button>
      </Link>
    </div>
  );
}