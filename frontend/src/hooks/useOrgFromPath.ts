'use client';

import { useEffect, useMemo, useState } from 'react';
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

export interface OrgFromPathResult {
  org: OrganizationBySlug | null;
  /** True while fetching org for the current path slug (or before first fetch completes). */
  isResolving: boolean;
}

function orgSlugFromPathname(pathname: string): string | null {
  const first = pathname.split('/').filter(Boolean)[0];
  if (!first || RESERVED_FIRST_SEGMENTS.has(first)) {
    return null;
  }
  return first;
}

/**
 * Resolve organisation from the first URL segment (org-scoped routes).
 * Header lives outside OrgProvider, so this keeps nav org-aware.
 */
export function useOrgFromPath(): OrgFromPathResult {
  const pathname = usePathname();
  const slugCandidate = useMemo(() => orgSlugFromPathname(pathname), [pathname]);
  const [org, setOrg] = useState<OrganizationBySlug | null>(null);
  const [resolvedSlug, setResolvedSlug] = useState<string | null>(null);

  const isResolving = slugCandidate !== null && resolvedSlug !== slugCandidate;

  useEffect(() => {
    if (!slugCandidate) {
      setOrg(null);
      setResolvedSlug(null);
      return;
    }

    let cancelled = false;
    organizationsApi.getBySlug(slugCandidate).then((res) => {
      if (cancelled) return;
      setOrg(res.data ?? null);
      setResolvedSlug(slugCandidate);
    });
    return () => {
      cancelled = true;
    };
  }, [slugCandidate]);

  return { org, isResolving };
}