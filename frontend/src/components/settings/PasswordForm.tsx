'use client';

import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { useTranslations } from 'next-intl';
import { userApi } from '@/lib/api';
import { Button, Input } from '@/components/ui';
import { PasswordStrength } from '@/components/auth';
import { onRhfInvalid } from '@/lib/forms/scrollToFirstFieldError';

const passwordSchema = z
  .object({
    current_password: z.string().min(1),
    new_password: z.string().min(8),
    confirm_password: z.string().min(8),
  })
  .refine((data) => data.new_password === data.confirm_password, {
    path: ['confirm_password'],
  });

type PasswordFormData = z.infer<typeof passwordSchema>;

interface PasswordFormProps {
  onSuccess?: () => void;
}

export function PasswordForm({ onSuccess }: PasswordFormProps) {
  const t = useTranslations('Settings');
  const [serverError, setServerError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);

  const {
    register,
    handleSubmit,
    watch,
    reset,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<PasswordFormData>({
    resolver: zodResolver(passwordSchema),
    defaultValues: {
      current_password: '',
      new_password: '',
      confirm_password: '',
    },
  });

  const newPassword = watch('new_password');

  const onSubmit = async (data: PasswordFormData) => {
    setServerError(null);
    setSuccess(false);

    const response = await userApi.changePassword({
      current_password: data.current_password,
      new_password: data.new_password,
    });

    if (response.error) {
      if (response.error.message?.includes('incorrect')) {
        setError('current_password', { message: t('wrongPassword') });
      } else {
        setServerError(response.error.message || t('passwordChangeError'));
      }
    } else {
      setSuccess(true);
      reset();
      onSuccess?.();
    }
  };

  return (
    <form onSubmit={handleSubmit(onSubmit, onRhfInvalid)} className="space-y-4">
      {serverError && (
        <div className="p-3 bg-red-500/10 border border-red-500/30 rounded-lg text-red-600 dark:text-red-400 text-sm">
          {serverError}
        </div>
      )}

      {success && (
        <div className="p-3 bg-emerald-500/10 border border-emerald-500/30 rounded-lg text-emerald-600 dark:text-emerald-400 text-sm">
          {t('passwordChanged')}
        </div>
      )}

      <Input
        {...register('current_password')}
        type="password"
        label={t('currentPassword')}
        error={errors.current_password?.message}
        autoComplete="current-password"
      />

      <div className="space-y-2">
        <Input
          {...register('new_password')}
          type="password"
          label={t('newPassword')}
          error={errors.new_password ? t('passwordTooShort') : undefined}
          autoComplete="new-password"
        />
        <PasswordStrength password={newPassword} />
      </div>

      <Input
        {...register('confirm_password')}
        type="password"
        label={t('confirmNewPassword')}
        error={errors.confirm_password ? t('passwordMismatch') : undefined}
        autoComplete="new-password"
      />

      <div className="pt-2">
        <Button
          type="submit"
          variant="primary"
          disabled={isSubmitting}
        >
          {isSubmitting ? t('changingPassword') : t('changePassword')}
        </Button>
      </div>
    </form>
  );
}
