'use client';

import { useState, useEffect } from 'react';
import { useTranslations } from 'next-intl';
import { Link } from '@/i18n/routing';
import { adminApi, PlatformStats } from '@/lib/api';
import { Card } from '@/components/ui';
import { MessagingAttentionBanner } from '@/components/messaging/MessagingAttentionBanner';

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

  const [stats, setStats] = useState<PlatformStats | null>(null);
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
      } catch {
        setError('Failed to load dashboard data');
      }

      setIsLoading(false);
    }

    loadData();
  }, []);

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
    <div className="space-y-6">
      <MessagingAttentionBanner />
      <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
        <StatCard
          label={t('stats.totalUsers')}
          value={stats?.users.total || 0}
          href="/admin/users"
        />
        <StatCard
          label={t('stats.superAdmins')}
          value={stats?.users.by_role?.SUPER_ADMIN || 0}
          href="/admin/users?role=SUPER_ADMIN"
        />
      </div>
    </div>
  );
}