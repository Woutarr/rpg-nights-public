/**
 * API response and error types.
 */

export interface ApiError {
  status: number;
  message: string;
  detail?: string | Record<string, unknown> | unknown[];
  errors?: Record<string, string[]>;
}

export interface ApiResponse<T> {
  data: T | null;
  error: ApiError | null;
}

/**
 * User types (from backend schemas).
 */
export type GlobalRole = 'SUPER_ADMIN' | 'USER';

export interface UserOrgMembership {
  organization_id: string;
  organization_name: string;
  organization_slug: string;
  role: 'ADMIN' | 'GM' | 'MEMBER';
  can_collect_payments?: boolean;
  icon_url?: string | null;
}

export interface User {
  id: string;
  email: string;
  full_name: string | null;
  global_role: GlobalRole;
  store_credits?: number;
  organization_id?: string | null;
  locale: string;
  is_active: boolean;
  email_verified: boolean;
  must_change_password?: boolean;
  birth_date: string | null;
  avatar_url?: string | null;
  last_login: string | null;
  privacy_accepted_at: string | null;
  email_notifications?: boolean;
  discussion_email_default?: boolean;
  deletion_requested_at?: string | null;
  created_at: string;
  updated_at: string | null;
}

export interface EmailVerificationResponse {
  success: boolean;
  message: string;
}

export interface ResendVerificationResponse {
  success: boolean;
  message: string;
  seconds_remaining: number;
}

export interface LoginRequest {
  email: string;
  password: string;
  remember_me?: boolean;
}

export interface LoginResponse {
  access_token?: string | null;
  token_type: string;
  mfa_required?: boolean;
  mfa_token?: string | null;
  totp_enrolled?: boolean | null;
}

export interface MfaSetupStartResponse {
  provisioning_uri: string;
  manual_secret: string;
}

export interface MfaVerifyResponse {
  access_token: string;
  token_type: string;
  backup_codes?: string[] | null;
}

export interface RegisterRequest {
  email: string;
  password: string;
  full_name?: string;
  organization_slug: string;
  accept_privacy_policy: boolean;
}

export interface UserProfileUpdate {
  full_name?: string | null;
  locale?: string | null;
  birth_date?: string | null;
}

export interface PasswordChangeRequest {
  current_password: string;
  new_password: string;
}

export interface MfaAccountStatus {
  enabled: boolean;
  unused_backup_codes: number;
  can_disable: boolean;
}

export interface MfaSetupStartPayload {
  provisioning_uri: string;
  manual_secret: string;
}

export interface MfaBackupCodesPayload {
  backup_codes: string[];
}

export interface EmailChangeRequest {
  new_email: string;
  password: string;
}

export interface EmailChangeResponse {
  message: string;
}

export interface EmailChangeConfirmResponse {
  success: boolean;
  message: string;
}

export interface ForgotPasswordRequest {
  email: string;
}

export interface ForgotPasswordResponse {
  success: boolean;
  message: string;
}

export interface ResetPasswordRequest {
  token: string;
  new_password: string;
}

export interface ResetPasswordResponse {
  success: boolean;
  message: string;
}

/**
 * Admin types (SuperAdmin portal).
 */
export interface AdminUserOrganizationSummary {
  organization_id: string;
  organization_name: string;
  role: 'ADMIN' | 'GM' | 'MEMBER';
}

export interface AdminUser {
  id: string;
  email: string;
  full_name: string | null;
  global_role: GlobalRole;
  store_credits?: number;
  organization_id?: string | null;
  is_active: boolean;
  email_verified: boolean;
  invited_at?: string | null;
  organizations?: AdminUserOrganizationSummary[];
  created_at: string;
  last_login: string | null;
}

export interface PlatformStats {
  users: {
    total: number;
    by_role: Record<string, number>;
  };
}

export interface OrganizationAdminStats {
  member_count: number;
  upcoming_nights: number;
  published_tables: number;
  open_seats: number;
}