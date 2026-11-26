'use client';

import { useEffect } from 'react';
import { useRouter } from '@/i18n/routing';
import { useAuth } from '@/contexts/AuthContext';
import { useActiveOrg } from '@/contexts/ActiveOrgContext';
import { NightsBrowseView } from '@/components/nights/NightsBrowseView';

export default function NightsPage() {
  const router = useRouter();
  const { isAuthenticated, isLoading } = useAuth();
  const { activeOrg, isAllOrganizations } = useActiveOrg();

  useEffect(() => {
    if (isLoading || !isAuthenticated || isAllOrganizations || !activeOrg) {
      return;
    }
    router.replace(`/${activeOrg.slug}/nights`);
  }, [isLoading, isAuthenticated, isAllOrganizations, activeOrg, router]);

  if (
    isAuthenticated &&
    !isLoading &&
    activeOrg &&
    !isAllOrganizations
  ) {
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