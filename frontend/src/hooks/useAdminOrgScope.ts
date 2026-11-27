'use client';

import { useAuth } from '@/contexts/AuthContext';
import { useActiveOrg } from '@/contexts/ActiveOrgContext';

/**
 * Admin pages: scope data to the header-selected org unless super admin chose “all”.
 */
export function useAdminOrgScope() {
  const { user } = useAuth();
  const { activeOrganizationId, isAllOrganizations } = useActiveOrg();
  const isSuperAdmin = user?.global_role === 'SUPER_ADMIN';
  const showOrgPicker = Boolean(isSuperAdmin && isAllOrganizations);
  const lockedOrgId =
    !showOrgPicker && activeOrganizationId ? activeOrganizationId : '';

  return {
    isSuperAdmin,
    showOrgPicker,
    lockedOrgId,
    activeOrganizationId,
    isAllOrganizations,
  };
}