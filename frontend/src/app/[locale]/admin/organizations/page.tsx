'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import { Link, useRouter } from '@/i18n/routing';
import { useAuth } from '@/contexts/AuthContext';
import { useActiveOrg } from '@/contexts/ActiveOrgContext';
import { organizationsApi, Organization, OrganizationCreate } from '@/lib/api/endpoints/organizations';
import { Badge, Button, Card, Checkbox, Input, Modal, Select } from '@/components/ui';
import { ConfirmDialog } from '@/components/ui/ConfirmDialog';
import { DataGrid, type DataGridColumn } from '@/components/ui/DataGrid';
import { downloadCsvRows } from '@/lib/csv';
import { filterRowsBySearch, paginateRows, sortRows } from '@/lib/clientList';
import { formatDate } from '@/lib/utils';
import { TIMEZONE_OPTIONS } from '@/lib/timezones';
import { InviteLinkButton } from '@/components/organizations/InviteLinkButton';
import { useToast } from '@/contexts/ToastContext';
import { AdminPageHeader } from '@/components/admin/AdminPageHeader';
import { FilterField } from '@/components/admin/FilterBar';

export default function AdminOrganizationsPage() {
  const t = useTranslations('SuperAdmin.organizations');
  const tMsg = useTranslations('Messaging');
  const tc = useTranslations('Common');
  const locale = useLocale();
  const { user, refreshUser } = useAuth();
  const { setActiveOrgBySlug, refreshOrganizations } = useActiveOrg();
  const router = useRouter();
  const { showSuccess, showError } = useToast();

  const [organizations, setOrganizations] = useState<Organization[]>([]);
  const [loading, setLoading] = useState(true);
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [search, setSearch] = useState('');
  const [sort, setSort] = useState('name');
  const [skip, setSkip] = useState(0);
  const [pageSize, setPageSize] = useState(25);
  const [showArchived, setShowArchived] = useState(false);
  const [toArchive, setToArchive] = useState<Organization | null>(null);
  const [toPurge, setToPurge] = useState<Organization | null>(null);
  const [confirmSlug, setConfirmSlug] = useState('');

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
    const res = await organizationsApi.listAdmin(showArchived);
    if (res.data) setOrganizations(res.data);
    setLoading(false);
  }, [showArchived]);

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

  const runLifecycleAction = useCallback(
    async (
      request: () => Promise<{ error?: { message: string } | null }>,
      done: string
    ) => {
      setIsSubmitting(true);
      const res = await request();
      setIsSubmitting(false);
      if (res.error) {
        showError(res.error.message);
        return;
      }
      showSuccess(done);
      setToArchive(null);
      setToPurge(null);
      setConfirmSlug('');
      // The header switcher and memberships must drop or regain the organisation.
      refreshOrganizations();
      await Promise.all([refreshUser(), load()]);
    },
    [load, refreshOrganizations, refreshUser, showError, showSuccess]
  );

  const restoreOrg = useCallback(
    (org: Organization) =>
      runLifecycleAction(() => organizationsApi.restore(org.id), t('restored')),
    [runLifecycleAction, t]
  );

  const filteredOrgs = useMemo(() => {
    const needle = filterRowsBySearch(
      organizations,
      search,
      (org) => `${org.name} ${org.slug} ${org.timezone}`
    );
    return sortRows(needle, sort, (org, key) => {
      if (key === 'slug') return org.slug;
      if (key === 'timezone') return org.timezone;
      return org.name;
    });
  }, [organizations, search, sort]);

  const orgRows = useMemo(
    () => paginateRows(filteredOrgs, skip, pageSize),
    [filteredOrgs, skip, pageSize]
  );

  const columns = useMemo((): DataGridColumn<Organization>[] => {
    return [
      {
        id: 'name',
        header: t('colName'),
        sortable: true,
        sortKey: 'name',
        cell: (org) => (
          <div>
            <p className="font-medium text-slate-900 dark:text-white">{org.name}</p>
            <p className="text-sm text-slate-500">
              {org.slug} · {org.timezone}
            </p>
            {org.archived_at && org.purge_available_at ? (
              <div className="mt-1 flex items-center gap-2 flex-wrap">
                <Badge variant="warning" size="sm">
                  {t('archivedBadge')}
                </Badge>
                <span className="text-xs text-slate-500">
                  {t('deletableFrom', { date: formatDate(org.purge_available_at, locale) })}
                </span>
              </div>
            ) : null}
          </div>
        ),
      },
      {
        id: 'actions',
        header: t('colActions'),
        cell: (org) =>
          org.archived_at ? (
            <div className="flex items-center gap-2 flex-wrap">
              <Button
                type="button"
                variant="secondary"
                size="sm"
                disabled={isSubmitting}
                onClick={() => restoreOrg(org)}
              >
                {t('restore')}
              </Button>
              <Button
                type="button"
                variant="danger"
                size="sm"
                disabled={
                  !org.purge_available_at || new Date(org.purge_available_at) > new Date()
                }
                onClick={() => setToPurge(org)}
              >
                {t('deletePermanently')}
              </Button>
            </div>
          ) : (
            <div className="flex items-center gap-2 flex-wrap">
              <InviteLinkButton slug={org.slug} />
              <Link href="/admin/messaging/channels" onClick={() => setActiveOrgBySlug(org.slug)}>
                <Button type="button" variant="secondary" size="sm">
                  {tMsg('orgSettingsWhatsappLink')}
                </Button>
              </Link>
              <Button type="button" variant="ghost" size="sm" onClick={() => setToArchive(org)}>
                {t('archive')}
              </Button>
            </div>
          ),
      },
    ];
  }, [t, tMsg, setActiveOrgBySlug, locale, isSubmitting, restoreOrg]);

  if (user?.global_role !== 'SUPER_ADMIN') {
    return null;
  }

  return (
    <div className="space-y-6">
      <AdminPageHeader
        title={t('title')}
        actions={<Button onClick={() => setShowCreateModal(true)}>{t('create')}</Button>}
      />

      <Card className="p-4 space-y-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <FilterField size="search" className="sm:max-w-md">
            <Input
              label={t('search')}
              placeholder={t('searchPlaceholder')}
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setSkip(0);
              }}
            />
          </FilterField>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={() =>
              downloadCsvRows(
                ['name', 'slug', 'timezone'],
                filteredOrgs.map((org) => [org.name, org.slug, org.timezone]),
                'organizations.csv'
              )
            }
          >
            {t('downloadCsv')}
          </Button>
        </div>
        <Checkbox
          label={t('showArchived')}
          checked={showArchived}
          onChange={(e) => {
            setShowArchived(e.target.checked);
            setSkip(0);
          }}
        />
        {loading ? (
          <p className="text-slate-600 dark:text-slate-300">{tc('loading')}</p>
        ) : (
          <DataGrid
            columns={columns}
            rows={orgRows}
            rowKey={(org) => org.id}
            sort={sort}
            onSortChange={(s) => {
              setSort(s);
              setSkip(0);
            }}
            total={filteredOrgs.length}
            skip={skip}
            pageSize={pageSize}
            onPageChange={setSkip}
            onPageSizeChange={(size) => {
              setPageSize(size);
              setSkip(0);
            }}
            emptyMessage={t('empty')}
            previousLabel={tc('previous')}
            nextLabel={tc('next')}
          />
        )}
      </Card>

      <ConfirmDialog
        isOpen={toArchive !== null}
        onClose={() => setToArchive(null)}
        onConfirm={() => {
          if (!toArchive) return;
          runLifecycleAction(() => organizationsApi.archive(toArchive.id), t('archived'));
        }}
        title={t('archiveTitle', { name: toArchive?.name ?? '' })}
        message={t('archiveWarning')}
        confirmLabel={t('archive')}
        cancelLabel={tc('cancel')}
        isLoading={isSubmitting}
      />

      <ConfirmDialog
        isOpen={toPurge !== null}
        onClose={() => {
          setToPurge(null);
          setConfirmSlug('');
        }}
        onConfirm={() => {
          if (!toPurge) return;
          runLifecycleAction(
            () => organizationsApi.purge(toPurge.id, confirmSlug),
            t('deleted')
          );
        }}
        title={t('deleteTitle', { name: toPurge?.name ?? '' })}
        message={t('deleteWarning')}
        confirmLabel={t('deletePermanently')}
        cancelLabel={tc('cancel')}
        variant="danger"
        isLoading={isSubmitting}
        confirmDisabled={confirmSlug !== toPurge?.slug}
      >
        <Input
          label={t('typeSlug', { slug: toPurge?.slug ?? '' })}
          value={confirmSlug}
          onChange={(e) => setConfirmSlug(e.target.value)}
        />
      </ConfirmDialog>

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