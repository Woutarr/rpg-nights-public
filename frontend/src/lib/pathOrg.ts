const RESERVED_FIRST_SEGMENTS = new Set([
  'admin',
  'auth',
  'nights',
  'my',
  'privacy',
]);

/** Platform routes that must never get an org slug prefixed (e.g. /admin/messaging). */
const NO_ORG_SLUG_PREFIX = new Set(['admin', 'auth', 'my', 'privacy']);

/**
 * First path segment when it is an organisation slug (not a reserved app route).
 */
export function orgSlugFromPathname(pathname: string): string | null {
  const first = pathname.split('/').filter(Boolean)[0];
  if (!first || RESERVED_FIRST_SEGMENTS.has(first)) {
    return null;
  }
  return first;
}

export function isOrgScopedPath(pathname: string): boolean {
  return orgSlugFromPathname(pathname) !== null;
}

/**
 * Replace or inject org slug for public org-scoped routes (nights, home, auth).
 */
export function pathWithOrgSlug(pathname: string, orgSlug: string | null): string {
  const segments = pathname.split('/').filter(Boolean);
  const reserved = segments[0] && RESERVED_FIRST_SEGMENTS.has(segments[0]);

  if (!orgSlug) {
    if (!reserved && segments.length > 0 && !RESERVED_FIRST_SEGMENTS.has(segments[0])) {
      const rest = segments.slice(1);
      return rest.length ? `/${rest.join('/')}` : '/';
    }
    return pathname || '/';
  }

  if (!reserved && segments.length > 0 && !RESERVED_FIRST_SEGMENTS.has(segments[0])) {
    const rest = segments.slice(1);
    return rest.length ? `/${orgSlug}/${rest.join('/')}` : `/${orgSlug}`;
  }

  if (pathname === '/' || pathname === '') {
    return `/${orgSlug}`;
  }

  const firstSeg = segments[0];
  if (firstSeg && NO_ORG_SLUG_PREFIX.has(firstSeg)) {
    return pathname;
  }

  return `/${orgSlug}${pathname.startsWith('/') ? pathname : `/${pathname}`}`;
}