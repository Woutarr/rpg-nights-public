import { downloadApiCsv } from '@/lib/downloadApiCsv';
import { api } from '../client';

export interface AuditLogEntry {
  id: string;
  user_id: string | null;
  organization_id: string | null;
  action: string;
  entity_type: string;
  entity_id: string;
  old_data: Record<string, unknown> | null;
  new_data: Record<string, unknown> | null;
  created_at: string;
}

export interface PaginatedAuditLogs {
  items: AuditLogEntry[];
  total: number;
}

export type AuditListParams = {
  q?: string;
  action?: string;
  entity_type?: string;
  date_from?: string;
  date_to?: string;
  sort?: string;
  skip?: number;
  limit?: number;
};

function auditQuery(params?: AuditListParams): URLSearchParams {
  const q = new URLSearchParams();
  if (params?.q) q.set('q', params.q);
  if (params?.action) q.set('action', params.action);
  if (params?.entity_type) q.set('entity_type', params.entity_type);
  if (params?.date_from) q.set('date_from', params.date_from);
  if (params?.date_to) q.set('date_to', params.date_to);
  if (params?.sort) q.set('sort', params.sort);
  if (params?.skip !== undefined) q.set('skip', String(params.skip));
  if (params?.limit !== undefined) q.set('limit', String(params.limit));
  return q;
}

export const auditApi = {
  listForOrganization: (organizationId: string, params?: AuditListParams) => {
    const q = auditQuery(params).toString();
    const suffix = q ? `?${q}` : '';
    return api.get<PaginatedAuditLogs>(
      `/api/v1/admin/audit/organization/${organizationId}${suffix}`
    );
  },
  listPlatform: (params?: AuditListParams) => {
    const q = auditQuery(params).toString();
    const suffix = q ? `?${q}` : '';
    return api.get<PaginatedAuditLogs>(`/api/v1/admin/audit/platform${suffix}`);
  },
  downloadForOrganization: async (organizationId: string, params?: AuditListParams) => {
    const q = auditQuery(params);
    q.set('format', 'csv');
    await downloadApiCsv(
      `/api/v1/admin/audit/organization/${organizationId}?${q.toString()}`,
      'org-activity.csv'
    );
  },
  downloadPlatform: async (params?: AuditListParams) => {
    const q = auditQuery(params);
    q.set('format', 'csv');
    await downloadApiCsv(`/api/v1/admin/audit/platform?${q.toString()}`, 'platform-activity.csv');
  },
};