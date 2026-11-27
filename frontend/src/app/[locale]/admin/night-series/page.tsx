'use client';

import { useEffect, useMemo, useState } from 'react';
import { useTranslations } from 'next-intl';
import { Button, Input, Card, Select, Modal, Checkbox } from '@/components/ui';
import { TIMEZONE_OPTIONS } from '@/lib/timezones';
import { useAdminOrgScope } from '@/hooks/useAdminOrgScope';
import { AdminPageHeader } from '@/components/admin/AdminPageHeader';
import { OrgScopeEmptyState } from '@/components/admin/OrgScopeEmptyState';
import { nightsApi, NightSeries, NightSeriesFrequency, OrganizationSummary } from '@/lib/api';
import { organizationsApi, Organization } from '@/lib/api/endpoints/organizations';
import { useToast } from '@/contexts/ToastContext';

const WEEKDAYS = [
  { value: '0', label: 'Monday' },
  { value: '1', label: 'Tuesday' },
  { value: '2', label: 'Wednesday' },
  { value: '3', label: 'Thursday' },
  { value: '4', label: 'Friday' },
  { value: '5', label: 'Saturday' },
  { value: '6', label: 'Sunday' },
];

const DAYS_OF_MONTH = Array.from({ length: 31 }, (_, i) => ({
  value: String(i + 1),
  label: String(i + 1),
}));

function defaultOccursOn(): string {
  const d = new Date();
  d.setDate(d.getDate() + 7);
  return d.toISOString().slice(0, 10);
}

export default function AdminNightSeriesPage() {
  const t = useTranslations('Nights');
  const tNav = useTranslations('SuperAdmin');
  const tCommon = useTranslations('Common');
  const tAdmin = useTranslations('SuperAdmin.organizations');
  const { lockedOrgId, showOrgPicker } = useAdminOrgScope();
  const { showError } = useToast();
  const [organizations, setOrganizations] = useState<OrganizationSummary[]>([]);
  const [myOrg, setMyOrg] = useState<Organization | null>(null);
  const [series, setSeries] = useState<NightSeries[]>([]);
  const [organizationId, setOrganizationId] = useState('');
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [name, setName] = useState('Wednesday RPG');
  const [frequency, setFrequency] = useState<NightSeriesFrequency>('WEEKLY');
  const [weekday, setWeekday] = useState('2');
  const [dayOfMonth, setDayOfMonth] = useState('15');
  const [occursOn, setOccursOn] = useState(defaultOccursOn);
  const [waitlistEnabled, setWaitlistEnabled] = useState(true);

  const load = () => nightsApi.listSeries().then((r) => r.data && setSeries(r.data));

  useEffect(() => {
    load();
    nightsApi.listOrganizations().then((r) => r.data && setOrganizations(r.data));
  }, []);

  useEffect(() => {
    if (!lockedOrgId) return;
    setOrganizationId(lockedOrgId);
    organizationsApi.listAdmin().then((r) => {
      const org = r.data?.find((o) => o.id === lockedOrgId);
      if (org) setMyOrg(org);
    });
  }, [lockedOrgId]);

  const togglePublic = async () => {
    if (!myOrg) return;
    const res = await organizationsApi.updatePublicFlag(myOrg.id, !myOrg.is_public);
    if (res.error) showError(res.error.message);
    else if (res.data) setMyOrg(res.data);
  };

  const saveTimezone = async (timezone: string) => {
    if (!myOrg) return;
    const res = await organizationsApi.updateTimezone(myOrg.id, timezone);
    if (res.error) showError(res.error.message);
    else if (res.data) setMyOrg(res.data);
  };

  const orgOptions = useMemo(
    () => organizations.map((o) => ({ value: o.id, label: o.name })),
    [organizations]
  );

  const visibleSeries = useMemo(() => {
    if (!organizationId) return series;
    return series.filter((s) => s.organization_id === organizationId);
  }, [series, organizationId]);

  const closeModal = () => setShowCreateModal(false);

  const create = async () => {
    if (!organizationId) return;
    setIsSubmitting(true);
    const res = await nightsApi.createSeries({
      organization_id: organizationId,
      name,
      local_start_time: '19:00:00',
      local_end_time: '23:00:00',
      frequency,
      weekday: frequency === 'WEEKLY' ? Number(weekday) : undefined,
      day_of_month: frequency === 'MONTHLY' ? Number(dayOfMonth) : undefined,
      occurs_on: frequency === 'ONCE' ? occursOn : undefined,
      open_weeks: 4,
      waitlist_enabled: waitlistEnabled,
    });
    setIsSubmitting(false);
    if (res.error) {
      showError(res.error.message);
      return;
    }
    closeModal();
    load();
  };

  return (
    <div className="space-y-4">
      <AdminPageHeader
        title={tNav('nightSeries')}
        actions={
          <Button onClick={() => setShowCreateModal(true)} disabled={!organizationId}>
            {t('createSeries')}
          </Button>
        }
      />

      {myOrg && (
        <Card className="p-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="font-medium text-slate-900 dark:text-white">{myOrg.name}</p>
            <p className="text-sm text-slate-600 dark:text-slate-300">
              {myOrg.is_public ? tAdmin('public') : tAdmin('private')}
            </p>
          </div>
          <div className="flex flex-wrap items-end gap-3">
            <Select
              label={tAdmin('timezone')}
              value={myOrg.timezone}
              onChange={(e) => void saveTimezone(e.target.value)}
              options={[...TIMEZONE_OPTIONS]}
            />
            <Button variant="secondary" onClick={togglePublic}>
              {myOrg.is_public ? tAdmin('makePrivate') : tAdmin('makePublic')}
            </Button>
          </div>
        </Card>
      )}

      {showOrgPicker && !organizationId ? <OrgScopeEmptyState /> : null}

      <ul className="space-y-2">
        {visibleSeries.map((s) => (
          <li
            key={s.id}
            className="border border-slate-200 dark:border-slate-700 rounded p-3 text-sm text-slate-700 dark:text-slate-200"
          >
            <strong>{s.name}</strong> · {s.frequency.toLowerCase()}
            {s.frequency === 'ONCE' && s.occurs_on ? <> · {s.occurs_on}</> : <> · open {s.open_weeks} weeks</>}
          </li>
        ))}
      </ul>

      <Modal
        isOpen={showCreateModal}
        onClose={closeModal}
        title={t('createSeries')}
        footer={
          <div className="flex justify-end gap-3">
            <Button type="button" variant="ghost" onClick={closeModal} disabled={isSubmitting}>
              {tCommon('cancel')}
            </Button>
            <Button
              type="button"
              onClick={create}
              disabled={!organizationId || isSubmitting}
              isLoading={isSubmitting}
            >
              {tCommon('save')}
            </Button>
          </div>
        }
      >
        <div className="space-y-3">
          <Input label="Name" value={name} onChange={(e) => setName(e.target.value)} />
          <Select
            label={t('frequency')}
            value={frequency}
            onChange={(e) => setFrequency(e.target.value as NightSeriesFrequency)}
            options={[
              { value: 'WEEKLY', label: t('frequencyWeekly') },
              { value: 'MONTHLY', label: t('frequencyMonthly') },
              { value: 'ONCE', label: t('frequencyOnce') },
            ]}
          />
          {frequency === 'WEEKLY' && (
            <Select
              label={t('weekday')}
              value={weekday}
              onChange={(e) => setWeekday(e.target.value)}
              options={WEEKDAYS}
            />
          )}
          {frequency === 'MONTHLY' && (
            <Select
              label={t('dayOfMonth')}
              value={dayOfMonth}
              onChange={(e) => setDayOfMonth(e.target.value)}
              options={DAYS_OF_MONTH}
            />
          )}
          {frequency === 'ONCE' && (
            <Input
              label={t('occursOn')}
              type="date"
              value={occursOn}
              onChange={(e) => setOccursOn(e.target.value)}
            />
          )}
          <Checkbox
            label={t('waitlistEnabled')}
            checked={waitlistEnabled}
            onChange={(e) => setWaitlistEnabled(e.target.checked)}
          />
        </div>
      </Modal>
    </div>
  );
}