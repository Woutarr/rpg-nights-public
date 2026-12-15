'use client';

import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { useTranslations } from 'next-intl';
import { useRouter, Link } from '@/i18n/routing';
import { useAuth } from '@/contexts/AuthContext';
import { userApi } from '@/lib/api/endpoints/user';
import { resolvePostLoginPath } from '@/lib/loginRedirect';

/** Accounts created by a super admin must choose a new password first. */
const PASSWORD_CHANGE_PATH = '/my/settings?passwordChangeRequired=1';
import { Button, Input, Checkbox } from '@/components/ui';
import { SuperAdminMfaStep } from './SuperAdminMfaStep';
import { onRhfInvalid } from '@/lib/forms/scrollToFirstFieldError';

const loginSchema = z.object({
  email: z.string().email(),
  password: z.string().min(1),
  rememberMe: z.boolean().optional(),
});

type LoginFormData = z.infer<typeof loginSchema>;

interface LoginFormProps {
  redirectTo?: string;
}

export function LoginForm({ redirectTo = '/nights' }: LoginFormProps) {
  const t = useTranslations('Auth');
  const tErrors = useTranslations('Errors');
  const router = useRouter();
  const { login, refreshUser } = useAuth();
  const [serverError, setServerError] = useState<string | null>(null);
  const [mfaToken, setMfaToken] = useState<string | null>(null);
  const [totpEnrolled, setTotpEnrolled] = useState(false);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginFormData>({
    resolver: zodResolver(loginSchema),
    defaultValues: {
      email: '',
      password: '',
      rememberMe: false,
    },
  });

  const onSubmit = async (data: LoginFormData) => {
    setServerError(null);

    const result = await login({
      email: data.email,
      password: data.password,
      remember_me: data.rememberMe,
    });

    if (result.mfaRequired && result.mfaToken) {
      setMfaToken(result.mfaToken);
      setTotpEnrolled(Boolean(result.totpEnrolled));
      return;
    }

    if (result.success) {
      if (result.mustChangePassword) {
        router.push(PASSWORD_CHANGE_PATH);
        return;
      }
      const memRes = await userApi.getMyOrganizationMemberships();
      const destination =
        memRes.data && memRes.data.length > 0
          ? resolvePostLoginPath(memRes.data, redirectTo)
          : redirectTo;
      router.push(destination);
    } else {
      // Map API errors to translated messages
      if (result.error?.includes('Invalid') || result.error?.includes('credentials')) {
        setServerError(t('invalidCredentials'));
      } else {
        setServerError(result.error || tErrors('generic'));
      }
    }
  };

  const finishMfaLogin = async () => {
    const me = await refreshUser();
    if (me?.must_change_password) {
      router.push(PASSWORD_CHANGE_PATH);
      return;
    }
    const memRes = await userApi.getMyOrganizationMemberships();
    const destination =
      memRes.data && memRes.data.length > 0
        ? resolvePostLoginPath(memRes.data, redirectTo)
        : redirectTo;
    router.push(destination);
  };

  if (mfaToken) {
    return (
      <SuperAdminMfaStep
        mfaToken={mfaToken}
        totpEnrolled={totpEnrolled}
        onSuccess={finishMfaLogin}
        onCancel={() => {
          setMfaToken(null);
          setTotpEnrolled(false);
        }}
      />
    );
  }

  return (
    <form onSubmit={handleSubmit(onSubmit, onRhfInvalid)} className="space-y-4">
      {serverError && (
        <div className="p-3 bg-red-500/10 border border-red-500/30 rounded-lg text-red-400 text-sm">
          {serverError}
        </div>
      )}

      <Input
        {...register('email')}
        type="email"
        label={t('email')}
        placeholder="you@example.com"
        error={errors.email?.message}
        autoComplete="email"
        autoFocus
      />

      <Input
        {...register('password')}
        type="password"
        label={t('password')}
        error={errors.password?.message}
        autoComplete="current-password"
      />

      <div className="flex items-center justify-between">
        <Checkbox {...register('rememberMe')} label={t('rememberMe')} />
        <Link
          href="/auth/forgot-password"
          className="text-sm text-ludis-primary hover:text-ludis-primary/80"
        >
          {t('forgotPassword')}
        </Link>
      </div>

      <Button
        type="submit"
        variant="primary"
        className="w-full"
        disabled={isSubmitting}
      >
        {isSubmitting ? '...' : t('loginButton')}
      </Button>
    </form>
  );
}
