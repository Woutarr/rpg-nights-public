'use client';

import { useCallback, useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { Link, useRouter } from '@/i18n/routing';
import { useAuth } from '@/contexts/AuthContext';
import { useActiveOrg } from '@/contexts/ActiveOrgContext';
import { organizationsApi, Organization, OrganizationCreate } from '@/lib/api/endpoints/organizations';
import { Button, Card, Input, Badge, Modal, Select } from '@/components/ui';
import { TIMEZONE_OPTIONS } from '@/lib/timezones';
import { InviteLinkButton } from '@/components/organizations/InviteLinkButton';
import { useToast } from '@/contexts/ToastContext';

export default function AdminOrganizationsPage() {
  const t = useTranslations('SuperAdmin.organizations');
  const tMsg = useTranslations('Messaging');
  const tc = useTranslations('Common');
  const { user } = useAuth();
  const { setActiveOrgBySlug } = useActiveOrg();
  const router = useRouter();
  const { showSuccess, showError } = useToast();

  const [organizations, setOrganizations] = useState<Organization[]>([]);
  const [loading, setLoading] = useState(true);
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [form, setForm] = useState<OrganizationCreate>({
    name: '',
    slug: '',
    contact_email: '',
    timezone: 'Europe/Amsterdam',
  });

  useEffect(() => {
    if (user && user.global_role !== 'SUPER_ADMIN') {
      router.push('/admin');
    }
  }, [user, router]);

  const load = useCallback(async () => {
    setLoading(true);
    const res = await organizationsApi.listAdmin();
    if (res.data) setOrganizations(res.data);
    setLoading(false);
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const closeModal = () => {
    setShowCreateModal(false);
    setForm({ name: '', slug: '', contact_email: '', timezone: 'Europe/Amsterdam' });
  };

  const createOrg = async () => {
    if (!form.name.trim() || !form.slug.trim()) return;
    setIsSubmitting(true);
    const res = await organizationsApi.create(form);
    setIsSubmitting(false);
    if (res.error) {
      showError(res.error.message);
      return;
    }
    showSuccess(t('created'));
    closeModal();
    load();
  };

  const togglePublic = async (org: Organization) => {
    const res = await organizationsApi.updatePublicFlag(org.id, !org.is_public);
    if (res.error) {
      showError(res.error.message);
      return;
    }
    load();
  };

  if (user?.global_role !== 'SUPER_ADMIN') {
    return null;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-xl font-semibold text-slate-900 dark:text-white">{t('title')}</h2>
        <Button onClick={() => setShowCreateModal(true)}>{t('create')}</Button>
      </div>

      <Card className="p-4">
        {loading ? (
          <p className="text-slate-600 dark:text-slate-300">{tc('loading')}</p>
        ) : organizations.length === 0 ? (
          <p className="text-slate-600 dark:text-slate-300">{t('empty')}</p>
        ) : (
          <ul className="divide-y divide-slate-200 dark:divide-slate-700">
            {organizations.map((org) => (
              <li key={org.id} className="py-3 flex flex-wrap items-center justify-between gap-2">
                <div>
                  <p className="font-medium text-slate-900 dark:text-white">{org.name}</p>
                  <p className="text-sm text-slate-500">
                    {org.slug} · {org.timezone}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <InviteLinkButton slug={org.slug} />
                  <Badge variant={org.is_public ? 'success' : 'default'}>
                    {org.is_public ? t('public') : t('private')}
                  </Badge>
                  <Button variant="secondary" size="sm" onClick={() => togglePublic(org)}>
                    {org.is_public ? t('makePrivate') : t('makePublic')}
                  </Button>
                  <Link
                    href="/admin/messaging"
                    onClick={() => setActiveOrgBySlug(org.slug)}
                  >
                    <Button variant="secondary" size="sm" type="button">
                      {tMsg('orgSettingsWhatsappLink')}
                    </Button>
                  </Link>
                </div>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <Modal
        isOpen={showCreateModal}
        onClose={closeModal}
        title={t('create')}
        footer={
          <div className="flex justify-end gap-3">
            <Button type="button" variant="ghost" onClick={closeModal} disabled={isSubmitting}>
              {tc('cancel')}
            </Button>
            <Button
              type="button"
              onClick={createOrg}
              disabled={!form.name.trim() || !form.slug.trim() || isSubmitting}
              isLoading={isSubmitting}
            >
              {tc('save')}
            </Button>
          </div>
        }
      >
        <div className="space-y-3">
          <Input
            label={t('name')}
            value={form.name}
            onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))}
          />
          <Input
            label={t('slug')}
            value={form.slug}
            onChange={(e) =>
              setForm((f) => ({
                ...f,
                slug: e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, ''),
              }))
            }
          />
          <Input
            label={t('contactEmail')}
            value={form.contact_email || ''}
            onChange={(e) => setForm((f) => ({ ...f, contact_email: e.target.value }))}
          />
          <Select
            label={t('timezone')}
            value={form.timezone || 'Europe/Amsterdam'}
            onChange={(e) => setForm((f) => ({ ...f, timezone: e.target.value }))}
            options={[...TIMEZONE_OPTIONS]}
          />
        </div>
      </Modal>
    </div>
  );
}