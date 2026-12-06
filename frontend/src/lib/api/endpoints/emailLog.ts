import { downloadApiCsv } from '@/lib/downloadApiCsv';
import { api } from '../client';

export interface EmailLogEntry {
  id: string;
  to_email: string;
  to_name: string | null;
  subject: string;
  status: string;
  backend: string;
  error_message: string | null;
  created_at: string;
}

export interface PaginatedEmailLogs {
  items: EmailLogEntry[];
  total: number;
}

export type EmailLogListParams = {
  q?: string;
  status?: string;
  date_from?: string;
  date_to?: string;
  sort?: string;
  skip?: number;
  limit?: number;
};

function emailLogQuery(params?: EmailLogListParams): URLSearchParams {
  const q = new URLSearchParams();
  if (params?.q) q.set('q', params.q);
  if (params?.status) q.set('status', params.status);
  if (params?.date_from) q.set('date_from', params.date_from);
  if (params?.date_to) q.set('date_to', params.date_to);
  if (params?.sort) q.set('sort', params.sort);
  if (params?.skip !== undefined) q.set('skip', String(params.skip));
  if (params?.limit !== undefined) q.set('limit', String(params.limit));
  return q;
}

export const emailLogApi = {
  list: (params?: EmailLogListParams) => {
    const q = emailLogQuery(params).toString();
    const suffix = q ? `?${q}` : '';
    return api.get<PaginatedEmailLogs>(`/api/v1/admin/email-logs${suffix}`);
  },
  download: async (params?: EmailLogListParams) => {
    const q = emailLogQuery(params);
    q.set('format', 'csv');
    await downloadApiCsv(`/api/v1/admin/email-logs?${q.toString()}`, 'email-log.csv');
  },
};