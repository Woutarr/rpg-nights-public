'use client';

import { useEffect } from 'react';
import { useRouter } from '@/i18n/routing';
import { useAuth } from '@/contexts/AuthContext';
import { useRedirectSuperAdminFromClubPlayer } from '@/hooks/useRedirectSuperAdminFromClubPlayer';
import { useActiveOrg } from '@/contexts/ActiveOrgContext';
import { NightsBrowseView } from '@/components/nights/NightsBrowseView';

export default function NightsPage() {
  const router = useRouter();
  const { isAuthenticated, isLoading } = useAuth();
  const { activeOrg, isAllOrganizations } = useActiveOrg();
  const { blocked: superAdminBlocked } = useRedirectSuperAdminFromClubPlayer();

  useEffect(() => {
    if (isLoading) return;
    if (!isAuthenticated) {
      router.replace('/');
      return;
    }
    if (superAdminBlocked || isAllOrganizations || !activeOrg) {
      return;
    }
    router.replace(`/${activeOrg.slug}/nights`);
  }, [isLoading, isAuthenticated, superAdminBlocked, isAllOrganizations, activeOrg, router]);

  if (isLoading || !isAuthenticated) return null;
  if (superAdminBlocked) return null;

  if (activeOrg && !isAllOrganizations) {
    return null;
  }

  return (
    <NightsBrowseView
      fixedOrganizationId={
        isAllOrganizations ? undefined : activeOrg?.id
      }
    />
  );
}