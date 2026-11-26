import { api } from '../client';

export interface MessagingSettings {
  message_lang_en: boolean;
  message_lang_nl: boolean;
  local_send_time: string;
  schedule_enabled: boolean;
  timezone: string;
  updated_by_user_id?: string | null;
}

export interface MessagingSettingsUpdate {
  message_lang_en?: boolean;
  message_lang_nl?: boolean;
  local_send_time?: string;
  schedule_enabled?: boolean;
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
}

export const messagingApi = {
  getSettings: (organizationId: string) =>
    api.get<MessagingSettings>(
      `/api/v1/organizations/${organizationId}/messaging/settings`
    ),

  updateSettings: (organizationId: string, data: MessagingSettingsUpdate) =>
    api.put<MessagingSettings>(
      `/api/v1/organizations/${organizationId}/messaging/settings`,
      data
    ),

  getDigestPreview: (organizationId: string) =>
    api.get<DigestPreview>(
      `/api/v1/organizations/${organizationId}/messaging/open-seat-digest/preview`
    ),

  listRuns: (organizationId: string, limit = 50) =>
    api.get<MessageRun[]>(
      `/api/v1/organizations/${organizationId}/messaging/runs?limit=${limit}`
    ),
};