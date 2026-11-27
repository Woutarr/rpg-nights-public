/**
 * Build app paths scoped to an organisation URL prefix.
 */
export function scopedPath(orgSlug: string | undefined, path: string): string {
  const normalized = path.startsWith('/') ? path : `/${path}`;
  if (!orgSlug) {
    return normalized;
  }
  return `/${orgSlug}${normalized}`;
}

export function buildInviteRegisterPath(
  locale: string,
  orgSlug: string,
  origin?: string
): string {
  const path = `/${locale}/${orgSlug}/auth/register`;
  if (origin) {
    return `${origin.replace(/\/$/, '')}${path}`;
  }
  if (typeof window !== 'undefined') {
    return `${window.location.origin}${path}`;
  }
  return path;
}