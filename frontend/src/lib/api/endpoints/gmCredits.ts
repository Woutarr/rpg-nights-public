import { downloadApiCsv } from '@/lib/downloadApiCsv';
import { api } from '../client';

export interface GmCreditStore {
  id: string;
  organization_id: string;
  name: string;
  url?: string | null;
  archived_at?: string | null;
  created_at: string;
}

export interface GmCreditBalance {
  organization_id: string;
  available: number;
  reserved: number;
  earned_total: number;
  completed_total: number;
}

export interface GmCreditRedemption {
  id: string;
  organization_id: string;
  user_id: string;
  store_id: string;
  store_name: string;
  store_url?: string | null;
  amount: number;
  status: string;
  created_at: string;
  accepted_at?: string | null;
  completed_at?: string | null;
  cancelled_at?: string | null;
  rejected_at?: string | null;
}

export interface GmCreditLedgerEntry {
  id: string;
  entry_type: string;
  amount: number;
  created_at: string;
  night_table_id?: string | null;
  night_table_title?: string | null;
  occurrence_starts_at?: string | null;
}

export interface GmCreditAdminTransaction {
  id: string;
  kind: string;
  amount: number;
  created_at: string;
  user_name: string;
  user_email: string;
  detail?: string | null;
  status?: string | null;
}

export interface GmCreditHostSummary {
  user_id: string;
  full_name?: string | null;
  email: string;
  available: number;
  reserved: number;
  pending_requested_count: number;
  open_request?: GmCreditRedemption | null;
}

export interface GmCreditAdminOverview {
  organization_id: string;
  gm_credits_enabled: boolean;
  gm_credit_per_session: number;
  pending_requested_count: number;
  stores: GmCreditStore[];
  hosts: GmCreditHostSummary[];
  redemptions: GmCreditRedemption[];
}

export interface GmCreditMyOverview {
  organization_id: string;
  gm_credits_enabled: boolean;
  balance: GmCreditBalance;
  stores: GmCreditStore[];
  ledger: GmCreditLedgerEntry[];
  redemptions: GmCreditRedemption[];
  active_request?: GmCreditRedemption | null;
}

export const gmCreditsApi = {
  adminOverview: (organizationId: string) =>
    api.get<GmCreditAdminOverview>(`/api/v1/organizations/${organizationId}/gm-credits`),

  pendingCount: (organizationId: string) =>
    api.get<{ pending_requested_count: number }>(
      `/api/v1/organizations/${organizationId}/gm-credits/pending-count`
    ),

  listAdminTransactions: (
    organizationId: string,
    params?: {
      q?: string;
      amount?: number;
      date_from?: string;
      date_to?: string;
      sort?: string;
      skip?: number;
      limit?: number;
    }
  ) => {
    const q = new URLSearchParams();
    if (params?.q) q.set('q', params.q);
    if (params?.amount !== undefined) q.set('amount', String(params.amount));
    if (params?.date_from) q.set('date_from', params.date_from);
    if (params?.date_to) q.set('date_to', params.date_to);
    if (params?.sort) q.set('sort', params.sort);
    if (params?.skip !== undefined) q.set('skip', String(params.skip));
    if (params?.limit !== undefined) q.set('limit', String(params.limit));
    const suffix = q.toString() ? `?${q.toString()}` : '';
    return api.get<{ items: GmCreditAdminTransaction[]; total: number }>(
      `/api/v1/organizations/${organizationId}/gm-credits/transactions${suffix}`
    );
  },

  downloadAdminTransactionsCsv: async (
    organizationId: string,
    params?: {
      q?: string;
      amount?: number;
      date_from?: string;
      date_to?: string;
      sort?: string;
    }
  ) => {
    const q = new URLSearchParams({ format: 'csv' });
    if (params?.q) q.set('q', params.q);
    if (params?.amount !== undefined) q.set('amount', String(params.amount));
    if (params?.date_from) q.set('date_from', params.date_from);
    if (params?.date_to) q.set('date_to', params.date_to);
    if (params?.sort) q.set('sort', params.sort);
    await downloadApiCsv(
      `/api/v1/organizations/${organizationId}/gm-credits/transactions?${q.toString()}`,
      'gm-credit-transactions.csv'
    );
  },

  setEnabled: (organizationId: string, gm_credits_enabled: boolean) =>
    api.patch<GmCreditAdminOverview>(
      `/api/v1/organizations/${organizationId}/gm-credits-enabled`,
      { gm_credits_enabled }
    ),

  setCreditPerSession: (organizationId: string, gm_credit_per_session: number) =>
    api.patch<GmCreditAdminOverview>(
      `/api/v1/organizations/${organizationId}/gm-credit-per-session`,
      { gm_credit_per_session }
    ),

  createStore: (organizationId: string, data: { name: string; url?: string }) =>
    api.post<GmCreditStore>(
      `/api/v1/organizations/${organizationId}/gm-credit-stores`,
      data
    ),

  updateStore: (
    organizationId: string,
    storeId: string,
    data: { name?: string; url?: string }
  ) =>
    api.patch<GmCreditStore>(
      `/api/v1/organizations/${organizationId}/gm-credit-stores/${storeId}`,
      data
    ),

  archiveStore: (organizationId: string, storeId: string) =>
    api.post<GmCreditStore>(
      `/api/v1/organizations/${organizationId}/gm-credit-stores/${storeId}/archive`,
      {}
    ),

  acceptRedemption: (organizationId: string, redemptionId: string) =>
    api.post<GmCreditRedemption>(
      `/api/v1/organizations/${organizationId}/gm-credit-redemptions/${redemptionId}/accept`,
      {}
    ),

  rejectRedemption: (organizationId: string, redemptionId: string) =>
    api.post<GmCreditRedemption>(
      `/api/v1/organizations/${organizationId}/gm-credit-redemptions/${redemptionId}/reject`,
      {}
    ),

  completeRedemption: (organizationId: string, redemptionId: string) =>
    api.post<GmCreditRedemption>(
      `/api/v1/organizations/${organizationId}/gm-credit-redemptions/${redemptionId}/complete`,
      {}
    ),

  myOverview: (organizationId: string) =>
    api.get<GmCreditMyOverview>(
      `/api/v1/users/me/gm-credits?organization_id=${encodeURIComponent(organizationId)}`
    ),

  myNavVisible: (organizationId: string) =>
    api.get<{ visible: boolean }>(
      `/api/v1/users/me/gm-credits/visible?organization_id=${encodeURIComponent(organizationId)}`
    ),

  createRedemption: (
    organizationId: string,
    data: { store_id: string; amount: number }
  ) =>
    api.post<GmCreditRedemption>(
      `/api/v1/users/me/gm-credits/redemptions?organization_id=${encodeURIComponent(organizationId)}`,
      data
    ),

  updateRedemption: (redemptionId: string, data: { store_id?: string; amount?: number }) =>
    api.patch<GmCreditRedemption>(
      `/api/v1/users/me/gm-credits/redemptions/${redemptionId}`,
      data
    ),

  cancelRedemption: (redemptionId: string) =>
    api.post<GmCreditRedemption>(
      `/api/v1/users/me/gm-credits/redemptions/${redemptionId}/cancel`,
      {}
    ),
};