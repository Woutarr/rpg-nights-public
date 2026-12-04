'use client';

import { useEffect } from 'react';
import { useRouter } from '@/i18n/routing';
import { useAuth } from '@/contexts/AuthContext';
import { NightsBrowseView } from '@/components/nights/NightsBrowseView';
import { useOrg } from '@/contexts/OrgContext';
import { useRedirectSuperAdminFromClubPlayer } from '@/hooks/useRedirectSuperAdminFromClubPlayer';

export default function OrgNightsPage() {
  const org = useOrg();
  const router = useRouter();
  const { isAuthenticated, isLoading } = useAuth();
  const { blocked } = useRedirectSuperAdminFromClubPlayer();

  useEffect(() => {
    if (isLoading) return;
    if (!isAuthenticated) {
      router.replace(`/${org.slug}/auth/login`);
    }
  }, [isLoading, isAuthenticated, org.slug, router]);

  if (isLoading || !isAuthenticated || blocked) return null;

  return (
    <NightsBrowseView fixedOrganizationId={org.id} orgSlug={org.slug} />
  );
}