import { api } from '../client';

export interface MessageSchedule {
  message_type: string;
  label_key: string;
  description_key: string;
  schedule_kind: string;
  cadence_configurable: boolean;
  cadence: string;
  send_weekday?: number | null;
  enabled: boolean;
  local_send_time: string;
  channels: string[];
  languages: string[];
  discord_webhook_id?: string | null;
  whatsapp_group_jid?: string | null;
  whatsapp_group_name?: string | null;
  telegram_chat_id?: string | null;
  timezone: string;
  updated_by_user_id?: string | null;
  last_run_outcome?: string | null;
  last_run_date?: string | null;
}

export interface MessageScheduleUpdate {
  enabled?: boolean;
  local_send_time?: string;
  cadence?: string;
  send_weekday?: number | null;
  channels?: string[];
  languages?: string[];
  discord_webhook_id?: string | null;
  whatsapp_group_jid?: string | null;
  telegram_chat_id?: string | null;
}

export interface DigestPreview {
  target_date?: string | null;
  parts: string[];
  table_count: number;
  empty: boolean;
  window_start?: string;
  window_end?: string;
}

export interface MessageRun {
  id: string;
  message_type: string;
  channel?: string | null;
  run_local_date: string;
  window_start: string;
  window_end: string;
  table_ids: string[];
  outcome: string;
  error?: string | null;
  created_at: string;
  parts: string[];
  parts_sent: number;
  attempts: number;
  next_attempt_at?: string | null;
  is_test: boolean;
}

export interface MessageRunPage {
  items: MessageRun[];
  total: number;
  organization_timezone: string;
}

export interface MessageRunFilters {
  channel?: string;
  outcome?: string;
  messageType?: string;
  limit?: number;
  offset?: number;
}

export interface DiscordWebhook {
  id: string;
  label: string;
  masked_url?: string | null;
}

export interface DiscordIntegration {
  enabled: boolean;
  status: string;
  has_webhook: boolean;
  webhook_count?: number;
  masked_webhook?: string | null;
  last_success_at?: string | null;
  last_error?: string | null;
  last_error_at?: string | null;
  configured_by_user_id?: string | null;
  configured_by_name?: string | null;
  configured_at?: string | null;
}

export interface DiscordIntegrationUpdate {
  enabled?: boolean;
}

export interface DiscordWebhookCreate {
  label: string;
  webhook_url: string;
}

export interface DiscordTestResult {
  ok: boolean;
  error?: string | null;
}

export interface TelegramChat {
  id: string;
  label: string;
  chat_id: string;
}

export interface TelegramChatCreate {
  label: string;
  chat_id: string;
}

export interface TelegramIntegration {
  enabled: boolean;
  status: string;
  has_bot_token: boolean;
  chat_count?: number;
  masked_bot_token?: string | null;
  last_success_at?: string | null;
  last_error?: string | null;
  last_error_at?: string | null;
  configured_by_user_id?: string | null;
  configured_by_name?: string | null;
  configured_at?: string | null;
}

export interface TelegramIntegrationUpdate {
  enabled?: boolean;
  bot_token?: string;
}

export interface TelegramTestResult {
  ok: boolean;
  error?: string | null;
}

export const messagingApi = {
  listMessages: (organizationId: string) =>
    api.get<MessageSchedule[]>(
      `/api/v1/organizations/${organizationId}/messaging/messages`
    ),

  getMessage: (organizationId: string, messageType: string) =>
    api.get<MessageSchedule>(
      `/api/v1/organizations/${organizationId}/messaging/messages/${messageType}`
    ),

  updateMessage: (organizationId: string, messageType: string, data: MessageScheduleUpdate) =>
    api.patch<MessageSchedule>(
      `/api/v1/organizations/${organizationId}/messaging/messages/${messageType}`,
      data
    ),

  getMessagePreview: (organizationId: string, messageType: string) =>
    api.get<DigestPreview>(
      `/api/v1/organizations/${organizationId}/messaging/messages/${messageType}/preview`
    ),

  getDigestPreview: (organizationId: string) =>
    api.get<DigestPreview>(
      `/api/v1/organizations/${organizationId}/messaging/open-seat-digest/preview`
    ),

  listMessageRuns: (organizationId: string, messageType: string, limit = 50) =>
    api.get<MessageRun[]>(
      `/api/v1/organizations/${organizationId}/messaging/messages/${messageType}/runs?limit=${limit}`
    ),

  listRuns: (organizationId: string, filters: MessageRunFilters = {}) => {
    const params = new URLSearchParams();
    if (filters.channel) params.set('channel', filters.channel);
    if (filters.outcome) params.set('outcome', filters.outcome);
    if (filters.messageType) params.set('message_type', filters.messageType);
    params.set('limit', String(filters.limit ?? 50));
    params.set('offset', String(filters.offset ?? 0));
    return api.get<MessageRunPage>(
      `/api/v1/organizations/${organizationId}/messaging/runs?${params.toString()}`
    );
  },

  getDiscordIntegration: (organizationId: string) =>
    api.get<DiscordIntegration>(
      `/api/v1/organizations/${organizationId}/messaging/integrations/discord`
    ),

  updateDiscordIntegration: (organizationId: string, data: DiscordIntegrationUpdate) =>
    api.put<DiscordIntegration>(
      `/api/v1/organizations/${organizationId}/messaging/integrations/discord`,
      data
    ),

  listDiscordWebhooks: (organizationId: string) =>
    api.get<DiscordWebhook[]>(
      `/api/v1/organizations/${organizationId}/messaging/discord/webhooks`
    ),

  createDiscordWebhook: (organizationId: string, data: DiscordWebhookCreate) =>
    api.post<DiscordWebhook>(
      `/api/v1/organizations/${organizationId}/messaging/discord/webhooks`,
      data
    ),

  deleteDiscordWebhook: (organizationId: string, webhookId: string) =>
    api.delete<void>(
      `/api/v1/organizations/${organizationId}/messaging/discord/webhooks/${webhookId}`
    ),

  testDiscordIntegration: (organizationId: string, webhookId?: string) =>
    api.post<DiscordTestResult>(
      `/api/v1/organizations/${organizationId}/messaging/integrations/discord/test`,
      webhookId ? { webhook_id: webhookId } : {}
    ),

  getTelegramIntegration: (organizationId: string) =>
    api.get<TelegramIntegration>(
      `/api/v1/organizations/${organizationId}/messaging/integrations/telegram`
    ),

  updateTelegramIntegration: (organizationId: string, data: TelegramIntegrationUpdate) =>
    api.put<TelegramIntegration>(
      `/api/v1/organizations/${organizationId}/messaging/integrations/telegram`,
      data
    ),

  listTelegramChats: (organizationId: string) =>
    api.get<TelegramChat[]>(
      `/api/v1/organizations/${organizationId}/messaging/telegram/chats`
    ),

  createTelegramChat: (organizationId: string, data: TelegramChatCreate) =>
    api.post<TelegramChat>(
      `/api/v1/organizations/${organizationId}/messaging/telegram/chats`,
      data
    ),

  deleteTelegramChat: (organizationId: string, chatId: string) =>
    api.delete<void>(
      `/api/v1/organizations/${organizationId}/messaging/telegram/chats/${chatId}`
    ),

  testTelegramIntegration: (organizationId: string, chatId?: string) =>
    api.post<TelegramTestResult>(
      `/api/v1/organizations/${organizationId}/messaging/integrations/telegram/test`,
      chatId ? { chat_id: chatId } : {}
    ),

  listAttention: () =>
    api.get<MessagingAttentionItem[]>(`/api/v1/messaging/attention`),

  getWhatsAppIntegration: (organizationId: string) =>
    api.get<WhatsAppIntegration>(
      `/api/v1/organizations/${organizationId}/messaging/integrations/whatsapp`
    ),

  updateWhatsAppIntegration: (organizationId: string, data: WhatsAppIntegrationUpdate) =>
    api.put<WhatsAppIntegration>(
      `/api/v1/organizations/${organizationId}/messaging/integrations/whatsapp`,
      data
    ),

  acknowledgeWhatsAppDisclosure: (organizationId: string) =>
    api.post<WhatsAppIntegration>(
      `/api/v1/organizations/${organizationId}/messaging/integrations/whatsapp/disclosure`,
      {}
    ),

  startWhatsAppLink: (organizationId: string, data: WhatsAppLinkStart) =>
    api.post<WhatsAppLinkStatus>(
      `/api/v1/organizations/${organizationId}/messaging/integrations/whatsapp/link`,
      data
    ),

  getWhatsAppLinkStatus: (organizationId: string) =>
    api.get<WhatsAppLinkStatus>(
      `/api/v1/organizations/${organizationId}/messaging/integrations/whatsapp/link`
    ),

  listWhatsAppGroups: (organizationId: string) =>
    api.get<WhatsAppGroupList>(
      `/api/v1/organizations/${organizationId}/messaging/integrations/whatsapp/groups`
    ),

  selectWhatsAppGroup: (organizationId: string, data: WhatsAppGroupSelect) =>
    api.put<WhatsAppIntegration>(
      `/api/v1/organizations/${organizationId}/messaging/integrations/whatsapp/group`,
      data
    ),

  testWhatsAppIntegration: (organizationId: string) =>
    api.post<WhatsAppTestResult>(
      `/api/v1/organizations/${organizationId}/messaging/integrations/whatsapp/test`,
      {}
    ),

  unlinkWhatsAppIntegration: (organizationId: string) =>
    api.delete<WhatsAppIntegration>(
      `/api/v1/organizations/${organizationId}/messaging/integrations/whatsapp`
    ),
};

export interface MessagingAttentionItem {
  organization_id: string;
  organization_name: string;
  organization_slug: string;
  channel: string;
  status: string;
  attention_type?: string;
  last_error?: string | null;
  last_error_at?: string | null;
}

export interface WhatsAppIntegration {
  enabled: boolean;
  status: string;
  ui_status: string;
  disclosure_acknowledged: boolean;
  disclosure_ack_at?: string | null;
  phone_number?: string | null;
  masked_phone?: string | null;
  linked_by_name?: string | null;
  setup_requested_at?: string | null;
  setup_requested_by_name?: string | null;
  override_opted_out?: boolean;
  group_jid?: string | null;
  group_name?: string | null;
  community_jid?: string | null;
  last_success_at?: string | null;
  last_error?: string | null;
  last_error_at?: string | null;
}

export interface WhatsAppIntegrationUpdate {
  enabled?: boolean;
}

export interface WhatsAppLinkStart {
  method: 'qr' | 'pairing';
  phone?: string;
}

export interface WhatsAppLinkStatus {
  state: string;
  qr?: string | null;
  pairing_code?: string | null;
  phone?: string | null;
  error?: string | null;
}

export interface WhatsAppGroupCandidate {
  jid: string;
  name: string;
  isCommunityAnnounce: boolean;
  linkedParent?: string | null;
  selfIsAdmin: boolean;
  participantCount?: number;
}

export interface WhatsAppGroupList {
  auto_selected?: WhatsAppGroupCandidate | null;
  candidates: WhatsAppGroupCandidate[];
}

export interface WhatsAppGroupSelect {
  group_jid: string;
  group_name?: string;
  community_jid?: string;
}

export interface WhatsAppTestResult {
  ok: boolean;
  error?: string | null;
}