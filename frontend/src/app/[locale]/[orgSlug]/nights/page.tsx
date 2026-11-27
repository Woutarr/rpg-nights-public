'use client';

import { NightsBrowseView } from '@/components/nights/NightsBrowseView';
import { useOrg } from '@/contexts/OrgContext';

export default function OrgNightsPage() {
  const org = useOrg();
  return (
    <NightsBrowseView fixedOrganizationId={org.id} orgSlug={org.slug} />
  );
}