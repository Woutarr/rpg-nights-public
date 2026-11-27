'use client';

import { useEffect, useState } from 'react';
import { usePathname } from '@/i18n/routing';
import {
  organizationsApi,
  type OrganizationBySlug,
} from '@/lib/api/endpoints/organizations';

const RESERVED_FIRST_SEGMENTS = new Set([
  'admin',
  'auth',
  'nights',
  'my',
  'privacy',
]);

/**
 * Resolve organisation from the first URL segment (org-scoped routes).
 * Header lives outside OrgProvider, so this keeps nav org-aware.
 */
export function useOrgFromPath(): OrganizationBySlug | null {
  const pathname = usePathname();
  const [org, setOrg] = useState<OrganizationBySlug | null>(null);

  useEffect(() => {
    const first = pathname.split('/').filter(Boolean)[0];
    if (!first || RESERVED_FIRST_SEGMENTS.has(first)) {
      setOrg(null);
      return;
    }

    let cancelled = false;
    organizationsApi.getBySlug(first).then((res) => {
      if (cancelled) return;
      setOrg(res.data ?? null);
    });
    return () => {
      cancelled = true;
    };
  }, [pathname]);

  return org;
}