/**
 * Admin API endpoints.
 *
 * SuperAdmin operations for user and platform management.
 */

import { downloadApiCsv } from '@/lib/downloadApiCsv';
import { api } from '../client';
import {
  ApiResponse,
  AdminUser,
  GlobalRole,
  PlatformStats,
  OrganizationAdminStats,
} from '../types';

interface ListUsersParams {
  role?: GlobalRole;
  is_active?: boolean;
  q?: string;
  organization_id?: string;
  skip?: number;
  limit?: number;
}

export interface SuperAdminCreate {
  email: string;
  full_name?: string | null;
  locale?: string;
  password: string;
}

export interface AdminUserInviteCreate {
  email: string;
  full_name?: string | null;
  locale?: string;
  memberships?: {
    organization_id: string;
    role: UserOrgMembershipRole;
    can_collect_payments?: boolean;
  }[];
}

export type UserOrgMembershipRole = 'ADMIN' | 'GM' | 'MEMBER';

export interface UserOrganizationMembership {
  organization_id: string;
  organization_name: string;
  role: UserOrgMembershipRole;
  can_collect_payments?: boolean;
}

export const adminApi = {
  /**
   * List all users with optional filters.
   * Requires: SUPER_ADMIN
   */
  listUsers: async (
    params?: ListUsersParams & { sort?: string }
  ): Promise<ApiResponse<{ items: AdminUser[]; total: number }>> => {
    const searchParams = new URLSearchParams();
    if (params?.role) searchParams.set('role', params.role);
    if (params?.is_active !== undefined) searchParams.set('is_active', String(params.is_active));
    if (params?.q) searchParams.set('q', params.q);
    if (params?.organization_id) searchParams.set('organization_id', params.organization_id);
    if (params?.skip !== undefined) searchParams.set('skip', String(params.skip));
    if (params?.limit !== undefined) searchParams.set('limit', String(params.limit));
    if (params?.sort) searchParams.set('sort', params.sort);

    const query = searchParams.toString();
    return api.get<{ items: AdminUser[]; total: number }>(
      `/api/v1/admin/users${query ? `?${query}` : ''}`
    );
  },

  downloadUsersCsv: async (
    params?: ListUsersParams & { sort?: string }
  ): Promise<void> => {
    const searchParams = new URLSearchParams({ format: 'csv' });
    if (params?.role) searchParams.set('role', params.role);
    if (params?.is_active !== undefined) searchParams.set('is_active', String(params.is_active));
    if (params?.q) searchParams.set('q', params.q);
    if (params?.organization_id) searchParams.set('organization_id', params.organization_id);
    if (params?.sort) searchParams.set('sort', params.sort);
    await downloadApiCsv(`/api/v1/admin/users?${searchParams.toString()}`, 'users.csv');
  },

  /**
   * Get a specific user by ID.
   * Requires: SUPER_ADMIN
   */
  getUser: async (userId: string): Promise<ApiResponse<AdminUser>> => {
    return api.get<AdminUser>(`/api/v1/admin/users/${userId}`);
  },

  /**
   * Update a user's global role.
   * Requires: SUPER_ADMIN
   */
  updateUserRole: async (
    userId: string,
    globalRole: GlobalRole
  ): Promise<ApiResponse<AdminUser>> => {
    return api.patch<AdminUser>(`/api/v1/admin/users/${userId}/role`, {
      global_role: globalRole,
    });
  },

  getUserOrganizationMemberships: async (
    userId: string
  ): Promise<ApiResponse<UserOrganizationMembership[]>> => {
    return api.get<UserOrganizationMembership[]>(
      `/api/v1/admin/users/${userId}/organization-memberships`
    );
  },

  setUserOrganizationMemberships: async (
    userId: string,
    memberships: {
      organization_id: string;
      role: UserOrgMembershipRole;
      can_collect_payments?: boolean;
    }[]
  ): Promise<ApiResponse<UserOrganizationMembership[]>> => {
    return api.put<UserOrganizationMembership[]>(
      `/api/v1/admin/users/${userId}/organization-memberships`,
      { memberships }
    );
  },

  /**
   * Activate or deactivate a user.
   * Requires: SUPER_ADMIN
   */
  updateUserStatus: async (
    userId: string,
    isActive: boolean
  ): Promise<ApiResponse<AdminUser>> => {
    return api.patch<AdminUser>(`/api/v1/admin/users/${userId}/status`, {
      is_active: isActive,
    });
  },

  /**
   * Get platform-wide statistics.
   * Requires: SUPER_ADMIN
   */
  getStats: async (): Promise<ApiResponse<PlatformStats>> => {
    return api.get<PlatformStats>('/api/v1/admin/stats');
  },

  getOrganizationStats: async (
    organizationId: string
  ): Promise<ApiResponse<OrganizationAdminStats>> => {
    return api.get<OrganizationAdminStats>(
      `/api/v1/admin/organizations/${organizationId}/stats`
    );
  },

  createUser: async (body: AdminUserInviteCreate): Promise<ApiResponse<AdminUser>> => {
    return api.post<AdminUser>('/api/v1/admin/users', body);
  },

  createSuperAdmin: async (body: SuperAdminCreate): Promise<ApiResponse<AdminUser>> => {
    return api.post<AdminUser>('/api/v1/admin/super-admins', body);
  },

  resendInvite: async (userId: string): Promise<ApiResponse<void>> => {
    return api.post<void>(`/api/v1/admin/users/${userId}/resend-invite`, {});
  },

  sendPasswordReset: async (userId: string): Promise<ApiResponse<void>> => {
    return api.post<void>(`/api/v1/admin/users/${userId}/password-reset`, {});
  },
};