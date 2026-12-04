'use client';

import { useEffect } from 'react';
import { useRouter } from '@/i18n/routing';
import { useAuth } from '@/contexts/AuthContext';
import { useOrg } from '@/contexts/OrgContext';
import { resolveHomeHref } from '@/lib/homeHref';

/** Legacy org root URL: redirect to the role-appropriate home. */
export default function OrgSlugHomeRedirect() {
  const router = useRouter();
  const { isAuthenticated, isLoading, user } = useAuth();
  const org = useOrg();

  useEffect(() => {
    if (isLoading) return;
    const href = resolveHomeHref({
      isAuthenticated,
      globalRole: user?.global_role,
      activeOrgSlug: org.slug,
      orgSlugFromPath: org.slug,
    });
    router.replace(href);
  }, [isLoading, isAuthenticated, user?.global_role, org.slug, router]);

  return null;
}