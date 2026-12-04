import type { GlobalRole } from '@/lib/api/types';
import { isSuperAdmin } from '@/lib/auth/roles';

export function resolveHomeHref(options: {
  isAuthenticated: boolean;
  globalRole?: GlobalRole | null;
  activeOrgSlug?: string | null;
  orgSlugFromPath?: string | null;
}): string {
  const { isAuthenticated, globalRole, activeOrgSlug, orgSlugFromPath } =
    options;

  if (!isAuthenticated) {
    return '/';
  }

  if (isSuperAdmin({ global_role: globalRole ?? undefined })) {
    return '/admin';
  }

  const slug = activeOrgSlug ?? orgSlugFromPath;
  if (slug) {
    return `/${slug}/nights`;
  }

  return '/nights';
}