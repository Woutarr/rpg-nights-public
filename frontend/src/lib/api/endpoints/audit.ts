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

export const auditApi = {
  listForOrganization: (organizationId: string, skip = 0, limit = 50) =>
    api.get<PaginatedAuditLogs>(
      `/api/v1/admin/audit/organization/${organizationId}`,
      { params: { skip, limit } }
    ),
  listPlatform: (skip = 0, limit = 50) =>
    api.get<PaginatedAuditLogs>('/api/v1/admin/audit/platform', {
      params: { skip, limit },
    }),
};