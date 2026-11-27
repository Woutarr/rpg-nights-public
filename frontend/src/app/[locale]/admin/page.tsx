'use client';

import { useState, useEffect } from 'react';
import { useTranslations } from 'next-intl';
import { Link } from '@/i18n/routing';
import { adminApi, PlatformStats, OrganizationAdminStats } from '@/lib/api';
import { Card } from '@/components/ui';
import { MessagingAttentionBanner } from '@/components/messaging/MessagingAttentionBanner';
import { AdminPageHeader } from '@/components/admin/AdminPageHeader';
import { useAuth } from '@/contexts/AuthContext';
import { useActiveOrg } from '@/contexts/ActiveOrgContext';

interface StatCardProps {
  label: string;
  value: number;
  href?: string;
}

function StatCard({ label, value, href }: StatCardProps) {
  const content = (
    <Card className="h-full">
      <Card.Content>
        <p
          className="text-sm font-medium mb-1"
          style={{ color: 'var(--color-text-secondary)' }}
        >
          {label}
        </p>
        <p
          className="text-3xl font-bold"
          style={{ color: 'var(--color-text-primary)' }}
        >
          {value}
        </p>
      </Card.Content>
    </Card>
  );

  if (href) {
    return (
      <Link href={href} className="block hover:opacity-80 transition-opacity">
        {content}
      </Link>
    );
  }

  return content;
}

export default function AdminDashboardPage() {
  const t = useTranslations('SuperAdmin');
  const { user } = useAuth();
  const { activeOrganizationId, isAllOrganizations } = useActiveOrg();
  const isSuperAdmin = user?.global_role === 'SUPER_ADMIN';

  const [stats, setStats] = useState<PlatformStats | null>(null);
  const [orgStats, setOrgStats] = useState<OrganizationAdminStats | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function loadData() {
      setIsLoading(true);
      setError(null);

      try {
        const statsResponse = await adminApi.getStats();

        if (statsResponse.error) {
          setError(statsResponse.error.message);
        } else if (statsResponse.data) {
          setStats(statsResponse.data);
        }

        if (activeOrganizationId && !isAllOrganizations) {
          const orgRes = await adminApi.getOrganizationStats(activeOrganizationId);
          if (orgRes.data) {
            setOrgStats(orgRes.data);
          }
        } else {
          setOrgStats(null);
        }
      } catch {
        setError('Failed to load dashboard data');
      }

      setIsLoading(false);
    }

    void loadData();
  }, [activeOrganizationId, isAllOrganizations]);

  if (isLoading) {
    return (
      <div className="animate-pulse space-y-6">
        <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
          {[1, 2, 3].map((i) => (
            <div
              key={i}
              className="h-24 rounded-lg"
              style={{ backgroundColor: 'var(--color-bg-secondary)' }}
            />
          ))}
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <Card>
        <Card.Content>
          <p style={{ color: 'var(--color-text-danger)' }}>{error}</p>
        </Card.Content>
      </Card>
    );
  }

  return (
    <div className="space-y-8">
      <AdminPageHeader title={t('dashboard')} />
      <MessagingAttentionBanner />

      {orgStats ? (
        <section className="space-y-3">
          <h3 className="text-sm font-semibold uppercase tracking-wide" style={{ color: 'var(--color-text-muted)' }}>
            {t('stats.orgSection')}
          </h3>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <StatCard label={t('stats.members')} value={orgStats.member_count} href="/admin/members" />
            <StatCard label={t('stats.upcomingNights')} value={orgStats.upcoming_nights} href="/admin/night-series" />
            <StatCard label={t('stats.publishedTables')} value={orgStats.published_tables} href="/admin/sessions" />
            <StatCard label={t('stats.openSeats')} value={orgStats.open_seats} href="/admin/sessions" />
          </div>
        </section>
      ) : null}

      {isSuperAdmin && stats ? (
        <section className="space-y-3">
          <h3 className="text-sm font-semibold uppercase tracking-wide" style={{ color: 'var(--color-text-muted)' }}>
            {t('stats.platformSection')}
          </h3>
          <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
            <StatCard
              label={t('stats.totalUsers')}
              value={stats.users.total || 0}
              href="/admin/users"
            />
            <StatCard
              label={t('stats.superAdmins')}
              value={stats.users.by_role?.SUPER_ADMIN || 0}
              href="/admin/users?role=SUPER_ADMIN"
            />
          </div>
        </section>
      ) : null}
    </div>
  );
}