'use client';

import { useEffect, useMemo } from 'react';
import { useTranslations } from 'next-intl';
import { useAuth } from '@/contexts/AuthContext';
import { useActiveOrg } from '@/contexts/ActiveOrgContext';
import { useRouter } from '@/i18n/routing';
import { Link, usePathname } from '@/i18n/routing';

interface AdminLayoutProps {
  children: React.ReactNode;
}

export default function AdminLayout({ children }: AdminLayoutProps) {
  const t = useTranslations('SuperAdmin');
  const router = useRouter();
  const pathname = usePathname();
  const { user, isLoading: authLoading, isAuthenticated } = useAuth();
  const { canAccessAdmin } = useActiveOrg();
  const isSuperAdmin = user?.global_role === 'SUPER_ADMIN';
  const isAdmin = canAccessAdmin;

  useEffect(() => {
    if (!authLoading && !isAuthenticated) {
      router.push('/auth/login');
    }
  }, [authLoading, isAuthenticated, router]);

  useEffect(() => {
    if (!authLoading && isAuthenticated && !isAdmin) {
      router.push('/');
    }
  }, [authLoading, isAuthenticated, isAdmin, router]);

  const navItems = useMemo(() => {
    const shared = [
      { href: '/admin', label: t('dashboard'), exact: true as const },
      { href: '/admin/sessions', label: t('sessionsNav') },
      { href: '/admin/members', label: t('membersNav') },
      { href: '/admin/venues', label: t('venues') },
      { href: '/admin/night-series', label: t('nightSeries') },
      { href: '/admin/game-systems', label: t('gameSystems') },
      { href: '/admin/messaging', label: t('messagingNav') },
    ];
    if (!isSuperAdmin) {
      return shared;
    }
    return [
      shared[0],
      { href: '/admin/users', label: t('users') },
      { href: '/admin/organizations', label: t('organizationsNav') },
      { href: '/admin/messaging-overview', label: t('messagingOverviewNav') },
      ...shared.slice(1),
    ];
  }, [isSuperAdmin, t]);

  if (authLoading || !isAuthenticated || !isAdmin) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="animate-pulse">
          <div className="h-8 w-48 rounded" style={{ backgroundColor: 'var(--color-bg-secondary)' }} />
        </div>
      </div>
    );
  }

  const isActive = (href: string, exact?: boolean) => {
    if (exact) {
      return pathname === href;
    }
    return pathname.startsWith(href);
  };

  return (
    <div className="max-w-6xl mx-auto">
      <h1
        className="text-2xl font-bold mb-6"
        style={{ color: 'var(--color-text-primary)' }}
      >
        {t('title')}
      </h1>

      <div
        className="flex border-b mb-6 overflow-x-auto"
        style={{ borderColor: 'var(--color-border)' }}
      >
        {navItems.map((item) => (
          <Link
            key={item.href}
            href={item.href}
            className="px-4 py-2 text-sm font-medium whitespace-nowrap border-b-2 -mb-px transition-colors"
            style={{
              borderColor: isActive(item.href, item.exact)
                ? 'var(--color-accent)'
                : 'transparent',
              color: isActive(item.href, item.exact)
                ? 'var(--color-accent)'
                : 'var(--color-text-secondary)',
            }}
          >
            {item.label}
          </Link>
        ))}
      </div>

      {children}
    </div>
  );
}
