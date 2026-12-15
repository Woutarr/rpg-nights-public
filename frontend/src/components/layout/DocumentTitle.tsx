'use client';

import { useEffect, useSyncExternalStore } from 'react';
import { useTranslations } from 'next-intl';
import { usePathname } from '@/i18n/routing';
import { useActiveOrg } from '@/contexts/ActiveOrgContext';
import { useOrgFromPath } from '@/hooks/useOrgFromPath';
import { APP_NAME, formatDocumentTitle, pageTitleKey } from '@/lib/pageTitle';

/* Page-level override (e.g. a table's own title), keyed by pathname so it never leaks to other routes. */
type Override = { pathname: string; title: string } | null;
let currentOverride: Override = null;
const listeners = new Set<() => void>();

function setOverride(next: Override) {
  currentOverride = next;
  listeners.forEach((l) => l());
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

/** Let a page replace the generic route title with something specific (e.g. the table name). */
export function usePageTitle(title: string | null | undefined) {
  const pathname = usePathname();
  useEffect(() => {
    if (!title) return;
    setOverride({ pathname, title });
    return () => {
      if (currentOverride?.pathname === pathname) setOverride(null);
    };
  }, [pathname, title]);
}

/** Keep the browser tab title in sync with the current page and organisation. */
export function DocumentTitle() {
  const t = useTranslations();
  const pathname = usePathname();
  const { activeOrg } = useActiveOrg();
  const { org: orgFromPath } = useOrgFromPath();
  const override = useSyncExternalStore(subscribe, () => currentOverride, () => null);

  const brand = orgFromPath?.name ?? activeOrg?.name ?? APP_NAME;
  const key = pageTitleKey(pathname);
  const page =
    override?.pathname === pathname
      ? override.title
      : key && t.has(`${key.namespace}.${key.key}`)
        ? t(`${key.namespace}.${key.key}`)
        : null;
  const title = formatDocumentTitle(page, brand);

  useEffect(() => {
    document.title = title;
  }, [title]);

  return null;
}
