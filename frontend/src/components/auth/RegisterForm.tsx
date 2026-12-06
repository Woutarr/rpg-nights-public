'use client';

import { useEffect, useMemo, useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { useTranslations } from 'next-intl';
import { Link } from '@/i18n/routing';
import { useAuth } from '@/contexts/AuthContext';
import { Button, Input, Checkbox, Select } from '@/components/ui';
import { organizationsApi } from '@/lib/api/endpoints/organizations';
import { PasswordStrength } from './PasswordStrength';
import { onRhfInvalid } from '@/lib/forms/scrollToFirstFieldError';

type RegisterFormData = {
  email: string;
  fullName?: string;
  password: string;
  confirmPassword: string;
  organizationSlug: string;
  acceptPrivacy: boolean;
};

export interface RegisterFormProps {
  /** When set (org invite URL), organisation is fixed and hidden. */
  organizationSlug?: string;
}

export function RegisterForm({ organizationSlug: fixedOrganizationSlug }: RegisterFormProps) {
  const t = useTranslations('Auth');
  const tErrors = useTranslations('Errors');
  const { register: registerUser } = useAuth();
  const [serverError, setServerError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);
  const [signupOrgs, setSignupOrgs] = useState<{ slug: string; name: string }[]>([]);
  const [orgsLoading, setOrgsLoading] = useState(!fixedOrganizationSlug);

  useEffect(() => {
    if (fixedOrganizationSlug) return;
    organizationsApi.listPublic().then((res) => {
      if (res.data) {
        setSignupOrgs(res.data.map((o) => ({ slug: o.slug, name: o.name })));
      }
      setOrgsLoading(false);
    });
  }, [fixedOrganizationSlug]);

  const registerSchema = useMemo(
    () =>
      z
        .object({
          email: z.string().email(),
          fullName: z.string().optional(),
          password: z.string().min(8),
          confirmPassword: z.string().min(8),
          organizationSlug: fixedOrganizationSlug
            ? z.string().optional()
            : z.string().min(1, t('organizationRequired')),
          acceptPrivacy: z.boolean(),
        })
        .refine((data) => data.password === data.confirmPassword, {
          path: ['confirmPassword'],
        })
        .refine((data) => data.acceptPrivacy === true, {
          path: ['acceptPrivacy'],
        }),
    [fixedOrganizationSlug, t]
  );

  const {
    register,
    handleSubmit,
    watch,
    setValue,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<RegisterFormData>({
    resolver: zodResolver(registerSchema),
    defaultValues: {
      email: '',
      fullName: '',
      password: '',
      confirmPassword: '',
      organizationSlug: fixedOrganizationSlug ?? '',
      acceptPrivacy: false,
    },
  });

  useEffect(() => {
    if (fixedOrganizationSlug) {
      setValue('organizationSlug', fixedOrganizationSlug);
    }
  }, [fixedOrganizationSlug, setValue]);

  const password = watch('password');

  const onSubmit = async (data: RegisterFormData) => {
    setServerError(null);

    const slug = fixedOrganizationSlug ?? data.organizationSlug;
    if (!slug) {
      setServerError(t('organizationRequired'));
      return;
    }

    const result = await registerUser({
      email: data.email,
      password: data.password,
      full_name: data.fullName || undefined,
      organization_slug: slug,
      accept_privacy_policy: data.acceptPrivacy,
    });

    if (result.success) {
      setSuccess(true);
      // Don't auto-redirect - let user read the verification email message
    } else {
      // Map API errors to translated messages
      if (result.error?.includes('email') && result.error?.includes('exists')) {
        setError('email', { message: t('emailExists') });
      } else {
        setServerError(result.error || tErrors('generic'));
      }
    }
  };

  if (success) {
    return (
      <div className="text-center py-8">
        <div className="text-4xl mb-4">&#9993;</div>
        <h3 className="text-lg font-semibold text-emerald-600 dark:text-emerald-400 mb-2">
          {t('registrationSuccess')}
        </h3>
        <p className="text-slate-600 dark:text-slate-400 mb-4">
          {t('checkYourEmail')}
        </p>
        <p className="text-sm text-slate-500 dark:text-slate-500">
          {t('verificationEmailSent')}
        </p>
      </div>
    );
  }

  return (
    <form onSubmit={handleSubmit(onSubmit, onRhfInvalid)} className="space-y-4">
      {serverError && (
        <div className="p-3 bg-red-500/10 border border-red-500/30 rounded-lg text-red-600 dark:text-red-400 text-sm">
          {serverError}
        </div>
      )}

      {!fixedOrganizationSlug && (
        <Select
          label={t('selectOrganization')}
          value={watch('organizationSlug')}
          onChange={(e) => setValue('organizationSlug', e.target.value, { shouldValidate: true })}
          options={[
            { value: '', label: orgsLoading ? '…' : t('chooseOrganization') },
            ...signupOrgs.map((o) => ({ value: o.slug, label: o.name })),
          ]}
          error={errors.organizationSlug?.message}
        />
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
        {...register('fullName')}
        type="text"
        label={t('fullName')}
        placeholder="Jane Doe"
        error={errors.fullName?.message}
        autoComplete="name"
      />

      <div className="space-y-2">
        <Input
          {...register('password')}
          type="password"
          label={t('password')}
          error={errors.password ? t('passwordTooShort') : undefined}
          autoComplete="new-password"
        />
        <PasswordStrength password={password} />
      </div>

      <Input
        {...register('confirmPassword')}
        type="password"
        label={t('confirmPassword')}
        error={errors.confirmPassword ? t('passwordMismatch') : undefined}
        autoComplete="new-password"
      />

      <div className="pt-2">
        <Checkbox
          {...register('acceptPrivacy')}
          error={errors.acceptPrivacy ? t('privacyRequired') : undefined}
          label={t.rich('privacyConsent', {
            link: (chunks) => (
              <Link
                href="/privacy"
                className="text-ludis-primary hover:underline"
                target="_blank"
              >
                {chunks}
              </Link>
            ),
          })}
        />
      </div>

      <Button
        type="submit"
        variant="primary"
        className="w-full"
        disabled={isSubmitting}
      >
        {isSubmitting ? '...' : t('registerButton')}
      </Button>
    </form>
  );
}
