'use client';

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  ReactNode,
} from 'react';
import {
  authApi,
  User,
  LoginRequest,
  RegisterRequest,
  getAccessToken,
  setAccessToken,
} from '@/lib/api';
import { userApi } from '@/lib/api/endpoints/user';
import type { UserOrgMembership } from '@/lib/api/types';

interface AuthContextType {
  user: User | null;
  orgMemberships: UserOrgMembership[];
  isOrgPlatformAdmin: boolean;
  primaryOrgAdminId: string | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  login: (data: LoginRequest) => Promise<{
    success: boolean;
    error?: string;
    mfaRequired?: boolean;
    mfaToken?: string;
    totpEnrolled?: boolean;
    mustChangePassword?: boolean;
  }>;
  register: (
    data: RegisterRequest
  ) => Promise<{ success: boolean; error?: string }>;
  logout: () => void;
  refreshUser: () => Promise<User | null>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [orgMemberships, setOrgMemberships] = useState<UserOrgMembership[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  const refreshUser = useCallback(async (): Promise<User | null> => {
    const token = getAccessToken();
    if (!token) {
      setUser(null);
      setOrgMemberships([]);
      setIsLoading(false);
      return null;
    }

    const response = await authApi.getCurrentUser();
    if (response.data) {
      setUser(response.data);
      const mem = await userApi.getMyOrganizationMemberships();
      setOrgMemberships(mem.data ?? []);
      setIsLoading(false);
      return response.data;
    }
    setAccessToken(null);
    setUser(null);
    setOrgMemberships([]);
    setIsLoading(false);
    return null;
  }, []);

  useEffect(() => {
    refreshUser();
  }, [refreshUser]);

  useEffect(() => {
    const onInvalidSession = () => {
      setAccessToken(null);
      setUser(null);
      setOrgMemberships([]);
    };
    window.addEventListener('sl:auth-invalid', onInvalidSession);
    return () => window.removeEventListener('sl:auth-invalid', onInvalidSession);
  }, []);

  const login = useCallback(
    async (data: LoginRequest) => {
      const response = await authApi.login(data);
      if (response.error) {
        return { success: false, error: response.error.message };
      }
      if (response.data?.mfa_required && response.data.mfa_token) {
        return {
          success: false,
          mfaRequired: true,
          mfaToken: response.data.mfa_token,
          totpEnrolled: response.data.totp_enrolled ?? false,
        };
      }
      const me = await refreshUser();
      return { success: true, mustChangePassword: Boolean(me?.must_change_password) };
    },
    [refreshUser]
  );

  const register = useCallback(async (data: RegisterRequest) => {
    const response = await authApi.register(data);
    if (response.error) {
      return { success: false, error: response.error.message };
    }
    return { success: true };
  }, []);

  const logout = useCallback(() => {
    authApi.logout();
    setUser(null);
    setOrgMemberships([]);
  }, []);

  const isOrgPlatformAdmin = useMemo(
    () =>
      user?.global_role === 'SUPER_ADMIN' ||
      orgMemberships.some((m) => m.role === 'ADMIN'),
    [user, orgMemberships]
  );

  const primaryOrgAdminId = useMemo(() => {
    const admin = orgMemberships.find((m) => m.role === 'ADMIN');
    return admin?.organization_id ?? null;
  }, [orgMemberships]);

  const value: AuthContextType = {
    user,
    orgMemberships,
    isOrgPlatformAdmin,
    primaryOrgAdminId,
    isLoading,
    isAuthenticated: !!user,
    login,
    register,
    logout,
    refreshUser,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextType {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}
