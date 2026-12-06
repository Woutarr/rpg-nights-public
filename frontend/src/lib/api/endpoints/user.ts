/**
 * User API endpoints.
 */

import { api } from '../client';
import {
  ApiResponse,
  User,
  UserProfileUpdate,
  PasswordChangeRequest,
  EmailChangeRequest,
  EmailChangeResponse,
  EmailChangeConfirmResponse,
  UserOrgMembership,
  MfaAccountStatus,
  MfaSetupStartPayload,
  MfaBackupCodesPayload,
} from '../types';

export const userApi = {
  /**
   * Get current user's profile.
   */
  getProfile: async (): Promise<ApiResponse<User>> => {
    return api.get<User>('/api/v1/users/me');
  },

  getMyOrganizationMemberships: async (): Promise<ApiResponse<UserOrgMembership[]>> => {
    return api.get<UserOrgMembership[]>('/api/v1/users/me/organization-memberships');
  },

  /**
   * Update current user's profile.
   */
  updateProfile: async (data: UserProfileUpdate): Promise<ApiResponse<User>> => {
    return api.put<User>('/api/v1/users/me', data);
  },

  uploadAvatar: (file: File) => {
    const form = new FormData();
    form.append('file', file);
    return api.upload<User>('/api/v1/users/me/avatar', form);
  },

  deleteAvatar: () => api.delete<User>('/api/v1/users/me/avatar'),

  exportMyData: async (): Promise<ApiResponse<Record<string, unknown>>> => {
    return api.get<Record<string, unknown>>('/api/v1/users/me/data-export');
  },

  updatePreferences: async (data: {
    email_notifications?: boolean;
    discussion_email_default?: boolean;
  }): Promise<ApiResponse<User>> => {
    return api.patch<User>('/api/v1/users/me/preferences', data);
  },

  requestAccountDeletion: async (password: string): Promise<ApiResponse<User>> => {
    return api.post<User>('/api/v1/users/me/delete-request', { password });
  },

  /**
   * Change current user's password.
   */
  changePassword: async (
    data: PasswordChangeRequest
  ): Promise<ApiResponse<{ message: string }>> => {
    return api.put<{ message: string }>('/api/v1/users/me/password', data);
  },

  getMfaStatus: async (): Promise<ApiResponse<MfaAccountStatus>> => {
    return api.get<MfaAccountStatus>('/api/v1/users/me/mfa');
  },

  startMfaSetup: async (
    currentPassword: string
  ): Promise<ApiResponse<MfaSetupStartPayload>> => {
    return api.post<MfaSetupStartPayload>('/api/v1/users/me/mfa/setup', {
      current_password: currentPassword,
    });
  },

  confirmMfaSetup: async (code: string): Promise<ApiResponse<MfaBackupCodesPayload>> => {
    return api.post<MfaBackupCodesPayload>('/api/v1/users/me/mfa/confirm', { code });
  },

  disableMfa: async (
    currentPassword: string,
    code: string
  ): Promise<ApiResponse<void>> => {
    return api.post<void>('/api/v1/users/me/mfa/disable', {
      current_password: currentPassword,
      code,
    });
  },

  regenerateMfaBackupCodes: async (
    currentPassword: string,
    code: string
  ): Promise<ApiResponse<MfaBackupCodesPayload>> => {
    return api.post<MfaBackupCodesPayload>('/api/v1/users/me/mfa/backup-codes', {
      current_password: currentPassword,
      code,
    });
  },

  /**
   * Request email change. Sends verification to new email.
   */
  requestEmailChange: async (
    data: EmailChangeRequest
  ): Promise<ApiResponse<EmailChangeResponse>> => {
    return api.put<EmailChangeResponse>('/api/v1/users/me/email', data);
  },

  /**
   * Verify and confirm email change.
   */
  verifyEmailChange: async (
    token: string
  ): Promise<ApiResponse<EmailChangeConfirmResponse>> => {
    return api.get<EmailChangeConfirmResponse>(
      `/api/v1/users/me/email/verify?token=${encodeURIComponent(token)}`
    );
  },
};