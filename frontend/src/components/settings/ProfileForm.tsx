'use client';

import { useMemo, useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { useTranslations } from 'next-intl';
import { useAuth } from '@/contexts/AuthContext';
import { userApi } from '@/lib/api';
import { Button, Input, Select } from '@/components/ui';
import { UserAvatar } from '@/components/ui/UserAvatar';
import { onRhfInvalid } from '@/lib/forms/scrollToFirstFieldError';

const BASE_LOCALE_OPTIONS = [
  { value: 'en', label: 'English' },
  { value: 'nl', label: 'Nederlands' },
] as const;

const profileSchema = z.object({
  full_name: z.string().max(255).optional().nullable(),
  birth_date: z.string().optional().nullable(),
  locale: z.string().optional().nullable(),
});

type ProfileFormData = z.infer<typeof profileSchema>;

interface ProfileFormProps {
  onSuccess?: () => void;
}

export function ProfileForm({ onSuccess }: ProfileFormProps) {
  const t = useTranslations('Settings');
  const { user, refreshUser } = useAuth();
  const [serverError, setServerError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);
  const [avatarBusy, setAvatarBusy] = useState(false);

  const localeOptions = useMemo(() => {
    const options: { value: string; label: string }[] = [...BASE_LOCALE_OPTIONS];
    const current = user?.locale;
    if (current && !options.some((o) => o.value === current)) {
      options.push({
        value: current,
        label: current === 'fr' ? 'Français (e-mails)' : current,
      });
    }
    return options;
  }, [user?.locale]);

  const {
    register,
    setValue,
    watch,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ProfileFormData>({
    resolver: zodResolver(profileSchema),
    defaultValues: {
      full_name: user?.full_name || '',
      birth_date: user?.birth_date || '',
      locale: user?.locale || 'en',
    },
  });

  const onSubmit = async (data: ProfileFormData) => {
    setServerError(null);
    setSuccess(false);

    const response = await userApi.updateProfile({
      full_name: data.full_name || null,
      birth_date: data.birth_date || null,
      locale: data.locale || null,
    });

    if (response.error) {
      setServerError(response.error.message || t('profileSaveError'));
    } else {
      setSuccess(true);
      await refreshUser();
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
          {t('profileSaved')}
        </div>
      )}

      <div className="space-y-2">
        <p className="text-sm font-medium text-slate-700 dark:text-slate-300">{t('avatar')}</p>
        <div className="flex flex-wrap items-center gap-3">
          <UserAvatar
            src={user?.avatar_url}
            name={user?.full_name || user?.email}
            size={64}
          />
          <div className="flex flex-wrap gap-2">
            <label className="inline-flex">
              <input
                type="file"
                accept="image/png,image/jpeg,image/webp"
                className="sr-only"
                disabled={avatarBusy}
                onChange={async (e) => {
                  const file = e.target.files?.[0];
                  if (!file) return;
                  setAvatarBusy(true);
                  const res = await userApi.uploadAvatar(file);
                  setAvatarBusy(false);
                  if (res.error) {
                    setServerError(res.error.message || t('profileSaveError'));
                  } else {
                    await refreshUser();
                  }
                  e.target.value = '';
                }}
              />
              <span className="cursor-pointer inline-flex items-center rounded-lg border px-3 py-2 text-sm">
                {t('avatarUpload')}
              </span>
            </label>
            <Button
              type="button"
              variant="secondary"
              size="sm"
              disabled={avatarBusy}
              onClick={async () => {
                setAvatarBusy(true);
                const res = await userApi.deleteAvatar();
                setAvatarBusy(false);
                if (res.error) {
                  setServerError(res.error.message || t('profileSaveError'));
                } else {
                  await refreshUser();
                }
              }}
            >
              {t('avatarRemove')}
            </Button>
          </div>
        </div>
        <p className="text-xs text-slate-500 dark:text-slate-400">{t('avatarHint')}</p>
      </div>

      <Input
        {...register('full_name')}
        type="text"
        label={t('fullName')}
        placeholder={t('fullNamePlaceholder')}
        error={errors.full_name?.message}
      />

      <Input
        name="birth_date"
        value={watch('birth_date') ?? ''}
        onChange={(e) => setValue('birth_date', e.target.value, { shouldDirty: true, shouldValidate: true })}
        type="date"
        label={t('birthDate')}
        helperText={t('birthDateHelper')}
        error={errors.birth_date?.message}
      />

      <Select
        {...register('locale')}
        label={t('locale')}
        options={localeOptions}
        error={errors.locale?.message}
      />

      <div className="pt-2">
        <Button
          type="submit"
          variant="primary"
          disabled={isSubmitting}
        >
          {isSubmitting ? t('saving') : t('saveProfile')}
        </Button>
      </div>
    </form>
  );
}