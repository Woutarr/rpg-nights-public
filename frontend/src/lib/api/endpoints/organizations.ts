import { api } from '../client';

export interface Organization {
  id: string;
  name: string;
  slug: string;
  legal_registration_number?: string | null;
  contact_email?: string | null;
  is_public: boolean;
  timezone: string;
  gm_credit_per_session?: number;
  gm_credits_enabled?: boolean;
  max_waitlist?: number;
  icon_url?: string | null;
  archived_at?: string | null;
  purge_available_at?: string | null;
  created_at: string;
  updated_at?: string | null;
}

export interface OrganizationCreate {
  name: string;
  slug: string;
  legal_registration_number?: string;
  contact_email?: string;
  timezone?: string;
}

export interface OrganizationUpdate {
  name?: string;
  legal_registration_number?: string;
  contact_email?: string;
  is_public?: boolean;
  timezone?: string;
}

export interface OrganizationBySlug extends Pick<Organization, 'id' | 'name' | 'slug' | 'timezone' | 'icon_url'> {
  is_public: boolean;
}

export interface HomePreviewTable {
  id: string;
  title: string;
  game_system_name?: string | null;
  cover_image_url?: string | null;
  min_age?: number | null;
  min_players?: number | null;
  max_players?: number | null;
  confirmed_count: number;
  occurrence_starts_at: string;
  occurrence_ends_at: string;
  venue_path?: string | null;
  description_excerpt?: string | null;
}

export interface HomePreviewOrgRow {
  id: string;
  name: string;
  slug: string;
  icon_url?: string | null;
  timezone: string;
  tables: HomePreviewTable[];
}

export interface JoinOrganizationResponse {
  organization_id: string;
  membership_id: string;
  role: OrganizationMemberRole;
  already_member: boolean;
}

export const organizationsApi = {
  getBySlug: (slug: string) =>
    api.get<OrganizationBySlug>(`/api/v1/organizations/by-slug/${encodeURIComponent(slug)}`),

  joinBySlug: (slug: string) =>
    api.post<JoinOrganizationResponse>(
      `/api/v1/organizations/by-slug/${encodeURIComponent(slug)}/join`,
      {}
    ),

  listPublic: () =>
    api.get<Pick<Organization, 'id' | 'name' | 'slug'>[]>('/api/v1/organizations/public'),

  homePreview: (organizationId?: string) => {
    const qs = organizationId ? `?organization_id=${encodeURIComponent(organizationId)}` : '';
    return api.get<HomePreviewOrgRow[]>(`/api/v1/organizations/home-preview${qs}`);
  },

  listAdmin: (includeArchived = false) =>
    api.get<Organization[]>(
      `/api/v1/organizations/${includeArchived ? '?include_archived=true' : ''}`
    ),

  archive: (id: string) =>
    api.post<Organization>(`/api/v1/organizations/${id}/archive`, {}),

  restore: (id: string) =>
    api.post<Organization>(`/api/v1/organizations/${id}/restore`, {}),

  purge: (id: string, confirmSlug: string) =>
    api.delete<void>(
      `/api/v1/organizations/${id}?confirm_slug=${encodeURIComponent(confirmSlug)}`
    ),

  get: (id: string) => api.get<Organization>(`/api/v1/organizations/${id}`),

  create: (data: OrganizationCreate) =>
    api.post<Organization>('/api/v1/organizations/', data),

  update: (id: string, data: OrganizationUpdate) =>
    api.put<Organization>(`/api/v1/organizations/${id}`, data),

  updatePublicFlag: (id: string, isPublic: boolean) =>
    api.patch<Organization>(`/api/v1/organizations/${id}/public`, { is_public: isPublic }),

  updateTimezone: (id: string, timezone: string) =>
    api.patch<Organization>(`/api/v1/organizations/${id}/timezone`, { timezone }),

  updateProfile: (id: string, data: { name: string }) =>
    api.patch<Organization>(`/api/v1/organizations/${id}/profile`, data),

  updateWaitlist: (id: string, max_waitlist: number) =>
    api.patch<Organization>(`/api/v1/organizations/${id}/waitlist`, {
      max_waitlist,
    }),

  listMembers: (organizationId: string) =>
    api.get<OrganizationMember[]>(`/api/v1/organizations/${organizationId}/members`),

  addMember: (
    organizationId: string,
    data: { user_id?: string; email?: string; role: OrganizationMemberRole }
  ) =>
    api.post<OrganizationMember>(
      `/api/v1/organizations/${organizationId}/members`,
      data
    ),

  updateMember: (
    organizationId: string,
    userId: string,
    data: { role?: OrganizationMemberRole; can_collect_payments?: boolean }
  ) =>
    api.patch<OrganizationMember>(
      `/api/v1/organizations/${organizationId}/members/${userId}`,
      data
    ),

  updateMemberRole: (
    organizationId: string,
    userId: string,
    role: OrganizationMemberRole
  ) =>
    organizationsApi.updateMember(organizationId, userId, { role }),

  removeMember: (organizationId: string, userId: string) =>
    api.delete<void>(`/api/v1/organizations/${organizationId}/members/${userId}`),

  sendMemberPasswordReset: (organizationId: string, userId: string) =>
    api.post<void>(
      `/api/v1/organizations/${organizationId}/members/${userId}/password-reset`,
      {}
    ),

  uploadIcon: (organizationId: string, file: File) => {
    const form = new FormData();
    form.append('file', file);
    return api.upload<Organization>(`/api/v1/organizations/${organizationId}/icon`, form);
  },

  deleteIcon: (organizationId: string) =>
    api.delete<Organization>(`/api/v1/organizations/${organizationId}/icon`),
};

export type OrganizationMemberRole = 'ADMIN' | 'GM' | 'MEMBER';

export interface OrganizationMember {
  membership_id: string;
  user_id: string;
  organization_id: string;
  email: string;
  full_name?: string | null;
  role: OrganizationMemberRole;
  can_collect_payments?: boolean;
  /** Account was created by invitation and not activated yet. */
  invite_pending?: boolean;
  /** Set on the add-member response when an invitation email was sent. */
  invited?: boolean;
}
