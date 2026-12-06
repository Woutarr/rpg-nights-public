'use client';

import { useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { nightsApi, NightTable } from '@/lib/api';
import { organizationsApi, OrganizationMember } from '@/lib/api/endpoints/organizations';
import { Button, Select } from '@/components/ui';
import { UserAvatar } from '@/components/ui/UserAvatar';
import { useToast } from '@/contexts/ToastContext';

interface NightTableCoGmSectionProps {
  table: NightTable;
  organizationId: string;
  isPrimaryHost: boolean;
  onRefresh: () => Promise<void>;
}

export function NightTableCoGmSection({
  table,
  organizationId,
  isPrimaryHost,
  onRefresh,
}: NightTableCoGmSectionProps) {
  const t = useTranslations('Nights');
  const { showError } = useToast();
  const [hosts, setHosts] = useState<OrganizationMember[]>([]);
  const [inviteUserId, setInviteUserId] = useState('');

  useEffect(() => {
    void organizationsApi.listMembers(organizationId).then((res) => {
      if (!res.data) return;
      const eligible = res.data.filter(
        (m) =>
          (m.role === 'GM' || m.role === 'ADMIN') && m.user_id !== table.created_by_user_id
      );
      setHosts(eligible);
    });
  }, [organizationId, table.created_by_user_id]);

  const coGms = table.co_gms ?? [];

  const invite = async () => {
    if (!inviteUserId) return;
    const res = await nightsApi.inviteCoGm(table.id, inviteUserId);
    if (res.error) {
      showError(res.error.message);
      return;
    }
    setInviteUserId('');
    await onRefresh();
  };

  const remove = async (userId: string) => {
    const res = await nightsApi.removeCoGm(table.id, userId);
    if (res.error) {
      showError(res.error.message);
      return;
    }
    await onRefresh();
  };

  return (
    <div className="space-y-3">
      <h3 className="text-sm font-semibold">{t('coGmTitle')}</h3>
      <ul className="space-y-2">
        {coGms.map((c) => (
          <li key={c.user_id} className="flex items-center gap-2 justify-between">
            <div className="flex items-center gap-2">
              <UserAvatar src={c.avatar_url} name={c.display_name} size={28} />
              <span className="text-sm">
                {c.display_name}
                {c.status === 'PENDING' ? ` (${t('coGmPending')})` : ''}
              </span>
            </div>
            {isPrimaryHost && (
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => void remove(c.user_id)}
              >
                {t('coGmRemove')}
              </Button>
            )}
          </li>
        ))}
      </ul>
      {isPrimaryHost && (
        <div className="flex flex-wrap gap-2 items-end">
          <Select
            label={t('coGmInvite')}
            value={inviteUserId}
            onChange={(e) => setInviteUserId(e.target.value)}
            options={[
              { value: '', label: t('coGmChoose') },
              ...hosts.map((h) => ({
                value: h.user_id,
                label: h.full_name || h.email,
              })),
            ]}
          />
          <Button type="button" onClick={() => void invite()} disabled={!inviteUserId}>
            {t('coGmSendInvite')}
          </Button>
        </div>
      )}
    </div>
  );
}