'use client';

import { useEffect, useMemo, useState } from 'react';
import { gmCreditsApi } from '@/lib/api/endpoints/gmCredits';
import { useAdminOrgScope } from '@/hooks/useAdminOrgScope';
import { useTranslations } from 'next-intl';
import { Link, usePathname } from '@/i18n/routing';
import { useAuth } from '@/contexts/AuthContext';
import { useActiveOrg } from '@/contexts/ActiveOrgContext';
import { OrgSwitcher } from '@/components/layout/OrgSwitcher';
import { Button } from '@/components/ui';
import { cn } from '@/lib/utils';

type NavItem = {
  href: string;
  label: string;
  exact?: boolean;
  badge?: number;
};

type NavGroup = {
  id: string;
  label?: string;
  items: NavItem[];
};

function isActive(pathname: string, href: string, exact?: boolean) {
  if (exact) {
    return pathname === href;
  }
  return pathname === href || pathname.startsWith(`${href}/`);
}

function NavLink({ item, pathname, onNavigate }: { item: NavItem; pathname: string; onNavigate?: () => void }) {
  const active = isActive(pathname, item.href, item.exact);
  return (
    <Link
      href={item.href}
      onClick={onNavigate}
      aria-current={active ? 'page' : undefined}
      className={cn(
        'flex items-center justify-between gap-2 rounded-lg px-3 py-2 text-sm font-medium transition-colors',
        active ? 'bg-slate-100 dark:bg-slate-800' : 'hover:bg-slate-50 dark:hover:bg-slate-800/60'
      )}
      style={{
        color: active ? 'var(--color-accent)' : 'var(--color-text-secondary)',
      }}
    >
      <span>{item.label}</span>
      {item.badge && item.badge > 0 ? (
        <span className="min-w-5 rounded-full bg-amber-500 px-1.5 py-0.5 text-center text-xs font-semibold text-white">
          {item.badge}
        </span>
      ) : null}
    </Link>
  );
}

export function AdminSidebar() {
  const t = useTranslations('SuperAdmin');
  const pathname = usePathname();
  const { user } = useAuth();
  const { showOrgSwitcher } = useActiveOrg();
  const { lockedOrgId } = useAdminOrgScope();
  const isSuperAdmin = user?.global_role === 'SUPER_ADMIN';
  const [mobileOpen, setMobileOpen] = useState(false);
  const [pendingCredits, setPendingCredits] = useState(0);

  useEffect(() => {
    if (!lockedOrgId) {
      setPendingCredits(0);
      return;
    }
    let cancelled = false;
    gmCreditsApi.pendingCount(lockedOrgId).then((res) => {
      if (!cancelled && res.data) {
        setPendingCredits(res.data.pending_requested_count);
      }
    });
    return () => {
      cancelled = true;
    };
  }, [lockedOrgId, pathname]);

  const groups = useMemo((): NavGroup[] => {
    const logsGroup: NavGroup = {
      id: 'logs',
      label: t('navGroupLogs'),
      items: [
        { href: '/admin/payment-log', label: t('paymentLogNav') },
        { href: '/admin/session-log', label: t('sessionLogNav') },
        ...(isSuperAdmin
          ? [
              { href: '/admin/email-log', label: t('emailLogNav') },
              { href: '/admin/activity', label: t('activityNav') },
              { href: '/admin/platform-activity', label: t('platformActivityNav') },
            ]
          : []),
      ],
    };

    const orgGroup: NavGroup = {
      id: 'org',
      label: t('navGroupOrg'),
      items: [
        { href: '/admin/sessions', label: t('sessionsNav') },
        { href: '/admin/night-series', label: t('nightSeries') },
        { href: '/admin/venues', label: t('venues') },
        { href: '/admin/members', label: t('membersNav') },
        {
          href: '/admin/credits',
          label: t('creditsNav'),
          badge: pendingCredits,
        },
        { href: '/admin/organization', label: t('orgSettingsNav') },
      ],
    };

    const messagingGroup: NavGroup = {
      id: 'messaging',
      label: t('navGroupMessaging'),
      items: [
        { href: '/admin/messaging/channels', label: t('messagingChannelsNav') },
        { href: '/admin/messaging/messages', label: t('messagingMessagesNav') },
        { href: '/admin/messaging/log', label: t('messagingLogNav') },
      ],
    };

    const platformGroup: NavGroup | null = isSuperAdmin
      ? {
          id: 'platform',
          label: t('navGroupPlatform'),
          items: [
            { href: '/admin/users', label: t('users') },
            { href: '/admin/organizations', label: t('organizationsNav') },
            { href: '/admin/game-systems', label: t('gameSystems') },
            { href: '/admin/messaging-overview', label: t('messagingOverviewNav') },
          ],
        }
      : null;

    return [
      {
        id: 'overview',
        items: [{ href: '/admin', label: t('dashboard'), exact: true }],
      },
      orgGroup,
      logsGroup,
      messagingGroup,
      ...(platformGroup ? [platformGroup] : []),
    ];
  }, [isSuperAdmin, pendingCredits, t]);

  const orgScopeForSidebar =
    showOrgSwitcher || isSuperAdmin ? (
      <div
        className="hidden lg:block pb-4 border-b"
        style={{ borderColor: 'var(--color-border)' }}
      >
        <p
          className="text-xs font-medium uppercase tracking-wide mb-2"
          style={{ color: 'var(--color-text-muted)' }}
        >
          {t('activeOrgLabel')}
        </p>
        {showOrgSwitcher ? (
          <OrgSwitcher
            showSeparator={false}
            className="w-full [&_select]:max-w-full [&_select]:w-full"
          />
        ) : (
          <p className="text-sm" style={{ color: 'var(--color-text-secondary)' }}>
            {t('singleOrgHint')}
          </p>
        )}
      </div>
    ) : null;

  const sidebarBody = (
    <nav className="space-y-6" aria-label={t('title')}>
      {orgScopeForSidebar}

      {groups.map((group) => (
        <div key={group.id}>
          {group.label ? (
            <p
              className="text-xs font-semibold uppercase tracking-wide mb-2 px-3"
              style={{ color: 'var(--color-text-muted)' }}
            >
              {group.label}
            </p>
          ) : null}
          <ul className="space-y-1">
            {group.items.map((item) => (
              <li key={item.href}>
                <NavLink
                  item={item}
                  pathname={pathname}
                  onNavigate={() => setMobileOpen(false)}
                />
              </li>
            ))}
          </ul>
        </div>
      ))}
    </nav>
  );

  return (
    <>
      <div className="lg:hidden mb-4 flex flex-wrap items-center gap-2">
        <Button type="button" variant="secondary" size="sm" onClick={() => setMobileOpen(true)}>
          {t('menu')}
        </Button>
        {showOrgSwitcher ? (
          <OrgSwitcher
            showSeparator={false}
            className="min-w-0 flex-1 [&_select]:max-w-full [&_select]:w-full"
          />
        ) : null}
      </div>

      {mobileOpen && (
        <button
          type="button"
          className="fixed inset-x-0 top-16 bottom-0 z-40 bg-black/40 lg:hidden"
          aria-label={t('closeMenu')}
          onClick={() => setMobileOpen(false)}
        />
      )}

      <aside
        className={cn(
          'fixed top-16 bottom-0 left-0 z-40 w-72 max-w-[85vw] transform bg-white dark:bg-slate-900 shadow-xl transition-transform duration-200 lg:static lg:top-auto lg:bottom-auto lg:z-0 lg:w-56 lg:max-w-none lg:shadow-none lg:transform-none lg:shrink-0 lg:border-r lg:pr-4 lg:sticky lg:top-20 lg:max-h-[calc(100vh-6rem)] lg:overflow-y-auto',
          mobileOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        )}
        style={{ borderColor: 'var(--color-border)' }}
      >
        <div className="flex h-full flex-col overflow-y-auto p-4 lg:p-0 lg:pt-0 lg:overflow-visible">
          <div className="flex items-center justify-between lg:hidden mb-4">
            <span className="font-semibold" style={{ color: 'var(--color-text-primary)' }}>
              {t('title')}
            </span>
            <Button type="button" variant="ghost" size="sm" onClick={() => setMobileOpen(false)}>
              {t('closeMenu')}
            </Button>
          </div>
          {sidebarBody}
        </div>
      </aside>
    </>
  );
}