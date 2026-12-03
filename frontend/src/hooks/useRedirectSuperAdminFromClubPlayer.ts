'use client';

import { useEffect } from 'react';
import { useRouter } from '@/i18n/routing';
import { useAuth } from '@/contexts/AuthContext';
import { isSuperAdmin } from '@/lib/auth/roles';

/** Send platform super admins away from player/GM club-night flows (they use Admin instead). */
export function useRedirectSuperAdminFromClubPlayer() {
  const { user, isLoading, isAuthenticated } = useAuth();
  const router = useRouter();
  const blocked = isAuthenticated && isSuperAdmin(user);

  useEffect(() => {
    if (isLoading || !blocked) return;
    router.replace('/admin');
  }, [isLoading, blocked, router]);

  return { blocked, isLoading };
}