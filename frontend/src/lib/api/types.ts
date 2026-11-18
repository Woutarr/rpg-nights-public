/**
 * API response and error types.
 */

export interface ApiError {
  status: number;
  message: string;
  detail?: string;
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
  role: 'ADMIN' | 'GM' | 'MEMBER';
}

export interface User {
  id: string;
  email: string;
  full_name: string | null;
  global_role: GlobalRole;
  store_credits?: number;
  organization_id?: string | null;
  timezone: string | null;
  locale: string;
  is_active: boolean;
  email_verified: boolean;
  birth_date: string | null;
  last_login: string | null;
  privacy_accepted_at: string | null;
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
  access_token: string;
  token_type: string;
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
  timezone?: string | null;
  locale?: string | null;
  birth_date?: string | null;
}

export interface PasswordChangeRequest {
  current_password: string;
  new_password: string;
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
 * Notification types.
 */
export type NotificationType =
  | 'SESSION_CANCELLED'
  | 'BOOKING_CONFIRMED'
  | 'WAITLIST_PROMOTED'
  | 'SESSION_REMINDER'
  | 'MODERATION_COMMENT'
  | 'SESSION_APPROVED'
  | 'SESSION_REJECTED'
  | 'CHANGES_REQUESTED';

export interface Notification {
  id: string;
  notification_type: NotificationType;
  channel: 'EMAIL' | 'PUSH' | 'IN_APP';
  subject: string;
  body: string | null;
  is_read: boolean;
  read_at: string | null;
  created_at: string;
  context: Record<string, unknown> | null;
}

export interface NotificationListResponse {
  notifications: Notification[];
  total: number;
  unread_count: number;
}

/**
 * Admin types (SuperAdmin portal).
 */
export interface AdminUser {
  id: string;
  email: string;
  full_name: string | null;
  global_role: GlobalRole;
  store_credits?: number;
  organization_id?: string | null;
  is_active: boolean;
  email_verified: boolean;
  created_at: string;
  last_login: string | null;
}

export interface PlatformStats {
  users: {
    total: number;
    by_role: Record<string, number>;
  };
}