import { api } from '../client';
import { WhatsAppIntegration, WhatsAppGroupSelect } from './messaging';

export interface MessagingOverviewRow {
  organization_id: string;
  organization_name: string;
  organization_slug: string;
  timezone: string;
  whatsapp_ui_status: string;
  whatsapp_masked_phone?: string | null;
  whatsapp_linked_by?: string | null;
  discord_status: string;
  discord_enabled: boolean;
  last_digest_date?: string | null;
  last_digest_outcome?: string | null;
  last_channel_error?: string | null;
}

export interface WhatsAppAdminTargetUpdate {
  group_jid?: string;
  group_name?: string;
  community_jid?: string;
  local_send_time?: string;
}

export const messagingAdminApi = {
  overview: () => api.get<MessagingOverviewRow[]>('/api/v1/admin/messaging/overview'),

  requestSetup: (organizationId: string) =>
    api.post<void>(`/api/v1/admin/messaging/orgs/${organizationId}/whatsapp/setup-request`, {}),

  cancelSetup: (organizationId: string) =>
    api.delete<void>(`/api/v1/admin/messaging/orgs/${organizationId}/whatsapp/setup-request`),

  revoke: (organizationId: string) =>
    api.post<WhatsAppIntegration>(
      `/api/v1/admin/messaging/orgs/${organizationId}/whatsapp/revoke`,
      {}
    ),

  optOutOverride: (organizationId: string) =>
    api.post<WhatsAppIntegration>(
      `/api/v1/admin/messaging/orgs/${organizationId}/whatsapp/opt-out`,
      {}
    ),

  updateTarget: (organizationId: string, data: WhatsAppAdminTargetUpdate) =>
    api.put<WhatsAppIntegration>(
      `/api/v1/admin/messaging/orgs/${organizationId}/whatsapp/target`,
      data
    ),
};