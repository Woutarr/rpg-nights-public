import type { GlobalRole } from '@/lib/api/types';

export function isSuperAdmin(user: { global_role?: GlobalRole } | null | undefined): boolean {
  return user?.global_role === 'SUPER_ADMIN';
}