import type { UserOrgMembership } from '@/lib/api/types';
import {
  ACTIVE_ORG_STORAGE_KEY,
  readStoredOrgSlug,
} from '@/lib/activeOrgStorage';

export function resolvePostLoginPath(
  memberships: UserOrgMembership[],
  fallback = '/nights'
): string {
  if (memberships.length === 0) {
    return fallback;
  }
  if (memberships.length === 1) {
    return `/${memberships[0].organization_slug}/nights`;
  }
  const stored = readStoredOrgSlug();
  if (stored) {
    const match = memberships.find((m) => m.organization_slug === stored);
    if (match) {
      return `/${match.organization_slug}/nights`;
    }
  }
  return `/${memberships[0].organization_slug}/nights`;
}

export { ACTIVE_ORG_STORAGE_KEY };