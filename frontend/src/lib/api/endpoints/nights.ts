import { downloadApiCsv } from '@/lib/downloadApiCsv';
import { api } from '../client';

export interface PaymentLogEntry {
  id: string;
  created_at: string;
  accepted_by_name: string;
  accepted_by_email: string;
  table_title: string;
  player_name: string;
  paid: boolean;
  no_show: boolean;
  booking_id: string;
}

export interface SessionEventEntry {
  id: string;
  created_at: string;
  action: string;
  entity_type: string;
  entity_id: string;
  actor_name: string;
  actor_user_id?: string | null;
  player_name?: string | null;
  table_title?: string | null;
  occurrence_starts_at?: string | null;
  status_before?: string | null;
  status_after?: string | null;
  cancel_cause?: string | null;
}

export interface SessionEventSummary {
  totals: Record<string, number>;
  daily: {
    day: string;
    signups: number;
    cancellations: number;
    no_shows: number;
    status_changes: number;
  }[];
  weekly: {
    week_start: string;
    signups: number;
    cancellations: number;
    no_shows: number;
    status_changes: number;
  }[];
  monthly: {
    month_start: string;
    signups: number;
    cancellations: number;
    no_shows: number;
    status_changes: number;
  }[];
  players: {
    player_user_id: string;
    player_name: string;
    signups: number;
    cancellations: number;
    no_shows: number;
  }[];
}

export interface OrganizationSummary {
  id: string;
  name: string;
  slug: string;
}

export interface Venue {
  id: string;
  organization_id: string;
  name: string;
  address?: string;
}

export interface Room {
  id: string;
  venue_id: string;
  name: string;
}

export interface RoomTable {
  id: string;
  room_id: string;
  label: string;
  max_players: number;
}

export type NightOccurrencePlayerVisibility = 'AUTO' | 'OPEN' | 'HIDDEN';

export interface NightOccurrence {
  id: string;
  series_id: string;
  organization_id: string;
  organization_timezone: string;
  starts_at: string;
  ends_at: string;
  status: string;
  bookable?: boolean;
  player_visibility?: NightOccurrencePlayerVisibility;
  series_min_age?: number | null;
  series_max_age?: number | null;
  series_room_table_ids?: string[] | null;
}

export interface NightResourceBlock {
  id: string;
  occurrence_id: string;
  venue_id?: string | null;
  room_id?: string | null;
  room_table_id?: string | null;
}

export type NightSeriesFrequency = 'WEEKLY' | 'BIWEEKLY' | 'MONTHLY' | 'ONCE';

export interface SeriesOverlapResolution {
  action: 'close_own' | 'close_other';
  other_series_id: string;
}

export interface NightSeries {
  id: string;
  organization_id: string;
  name: string;
  local_start_time: string;
  local_end_time: string;
  frequency: NightSeriesFrequency;
  weekday?: number | null;
  day_of_month?: number | null;
  occurs_on?: string | null;
  starts_on?: string;
  week_of_month?: number | null;
  waitlist_enabled: boolean;
  visible_occurrence_count: number;
  player_payments_enabled: boolean;
  min_age?: number | null;
  max_age?: number | null;
  locations_restricted?: boolean;
  room_table_ids?: string[] | null;
}

export interface NightSeriesDeletionPreview {
  permanent: boolean;
  upcoming_table_count: number;
  upcoming_booking_count: number;
}

export interface GameSystem {
  id: string;
  name: string;
  image_url?: string | null;
  image_external_url?: string | null;
}

export interface GameSystemImageProposal {
  id: string;
  image_url?: string | null;
  submitted_by_user_id: string;
  submitted_by_display_name: string;
  night_table_id: string;
  created_at: string;
}

export interface GameSystemAdmin extends GameSystem {
  pending_image_proposals?: GameSystemImageProposal[];
}

export interface NightTableParticipant {
  user_id: string;
  display_name: string;
  avatar_url?: string | null;
}

export interface NightTableCoGm {
  user_id: string;
  status: string;
  display_name: string;
  avatar_url?: string | null;
}

export interface SessionDiscussionPost {
  id: string;
  night_table_id: string;
  author_user_id: string;
  author_display_name: string;
  author_avatar_url?: string | null;
  body: string;
  created_at: string;
}

export interface SessionDiscussion {
  night_table_id: string;
  posts: SessionDiscussionPost[];
  can_post: boolean;
  read_only: boolean;
  discussion_email_muted: boolean;
  can_access: boolean;
}

export interface NightTable {
  id: string;
  occurrence_id?: string | null;
  room_table_id?: string | null;
  game_system_id?: string | null;
  game_system_name?: string;
  game_system_image_url?: string | null;
  table_image_url?: string | null;
  table_image_external_url?: string | null;
  cover_image_url?: string | null;
  created_by_user_id: string;
  title: string;
  description?: string;
  language?: string | null;
  min_age?: number;
  max_age?: number | null;
  min_players?: number | null;
  max_players?: number | null;
  room_table_max_players?: number | null;
  status: string;
  cancelled_at?: string | null;
  confirmed_count: number;
  waitlist_count: number;
  waitlist_enabled?: boolean;
  max_waitlist?: number | null;
  organization_id?: string;
  organization_timezone?: string;
  occurrence_starts_at?: string;
  occurrence_ends_at?: string;
  venue_path?: string;
  host?: NightTableParticipant;
  co_gms?: NightTableCoGm[];
  confirmed_players?: NightTableParticipant[];
  waitlist_players?: NightTableParticipant[];
  draft_roster_user_ids?: string[];
  draft_roster_players?: NightTablePlayer[];
}

export interface NightTablePlayer {
  user_id: string;
  display_name: string;
  avatar_url?: string | null;
}

export interface NightBooking {
  id: string;
  night_table_id: string;
  user_id: string;
  status: string;
  paid?: boolean;
}

export interface MyNightBooking {
  id: string;
  night_table_id: string;
  status: string;
  paid: boolean;
  player_payments_enabled: boolean;
  table_title: string;
  occurrence_starts_at: string;
  occurrence_ends_at: string;
  organization_id: string;
  organization_name: string;
  organization_slug: string;
  organization_timezone: string;
}

export interface NightTableAdminRow {
  id: string;
  title: string;
  status: string;
  host_user_id: string;
  host_name: string;
  host_store_credits: number;
  organization_id?: string | null;
  organization_name?: string | null;
  occurrence_starts_at?: string | null;
  venue_path?: string | null;
  game_system_name?: string | null;
  confirmed_count: number;
  paid_count: number;
  cancelled_at?: string | null;
  can_restore?: boolean;
}

export interface NightTableAdminBooking {
  id: string;
  user_id: string;
  display_name: string;
  status: string;
  paid: boolean;
}

export interface NightHistoryItem {
  id: string;
  title: string;
  status: string;
  organization_id: string;
  organization_name: string;
  organization_timezone: string;
  occurrence_starts_at: string;
  occurrence_ends_at: string;
  game_system_name?: string | null;
  venue_path?: string | null;
  host_name: string;
  confirmed_count: number;
  viewer_role: 'PLAYER' | 'HOST';
}

export interface NightHistoryParticipant {
  user_id: string;
  display_name: string;
  paid?: boolean | null;
  no_show?: boolean | null;
  booking_id?: string | null;
}

export interface NightHistoryDetail extends NightHistoryItem {
  player_payments_enabled?: boolean;
  description?: string | null;
  language?: string | null;
  min_age?: number | null;
  max_age?: number | null;
  min_players?: number | null;
  max_players?: number | null;
  host: NightHistoryParticipant;
  confirmed_players: NightHistoryParticipant[];
  can_restore?: boolean;
  status_before_cancel?: string | null;
}

export interface NightHistoryAdminRow extends NightHistoryItem {
  host_user_id: string;
  paid_count: number;
  player_payments_enabled?: boolean;
  can_restore?: boolean;
}

export interface NightPaymentCollectorPlayer {
  booking_id: string;
  display_name: string;
  paid: boolean;
  no_show: boolean;
}

export interface NightPaymentCollectorSession {
  night_table_id: string;
  title: string;
  host_name: string;
  status: string;
  confirmed_count: number;
  paid_count: number;
  players: NightPaymentCollectorPlayer[];
}

export interface NightPaymentDateOption {
  date: string;
  starts_at: string;
}

export interface NightPaymentsNight {
  organization_id: string;
  organization_timezone: string;
  date: string;
  dates: NightPaymentDateOption[];
  sessions: NightPaymentCollectorSession[];
}

export interface NightPaymentsTableUpdate {
  night_table_id: string;
  status: string;
  paid_count: number;
  confirmed_count: number;
  players: NightPaymentCollectorPlayer[];
}

export const nightsApi = {
  listNightOrganizers: () =>
    api.get<OrganizationSummary[]>('/api/v1/nights/organizers'),

  listHostOrganizers: () =>
    api.get<OrganizationSummary[]>('/api/v1/nights/organizers/host'),

  listOrganizations: () =>
    api.get<OrganizationSummary[]>('/api/v1/organizations/'),

  listVenues: (organizationId: string) =>
    api.get<Venue[]>(`/api/v1/nights/organizations/${organizationId}/venues`),
  createVenue: (data: { organization_id: string; name: string; address?: string }) =>
    api.post<Venue>('/api/v1/nights/venues', data),
  updateVenue: (
    venueId: string,
    data: { name?: string; address?: string | null }
  ) => api.patch<Venue>(`/api/v1/nights/venues/${venueId}`, data),
  deleteVenue: (venueId: string) =>
    api.delete<void>(`/api/v1/nights/venues/${venueId}`),
  listRooms: (venueId: string) =>
    api.get<Room[]>(`/api/v1/nights/venues/${venueId}/rooms`),
  createRoom: (data: { venue_id: string; name: string }) =>
    api.post<Room>('/api/v1/nights/rooms', data),
  updateRoom: (roomId: string, data: { name?: string }) =>
    api.patch<Room>(`/api/v1/nights/rooms/${roomId}`, data),
  deleteRoom: (roomId: string) => api.delete<void>(`/api/v1/nights/rooms/${roomId}`),
  listRoomTables: (roomId: string) =>
    api.get<RoomTable[]>(`/api/v1/nights/rooms/${roomId}/tables`),
  createRoomTable: (data: { room_id: string; label: string; max_players?: number }) =>
    api.post<RoomTable>('/api/v1/nights/room-tables', data),
  updateRoomTable: (roomTableId: string, data: { label?: string; max_players?: number }) =>
    api.patch<RoomTable>(`/api/v1/nights/room-tables/${roomTableId}`, data),
  deleteRoomTable: (roomTableId: string) =>
    api.delete<void>(`/api/v1/nights/room-tables/${roomTableId}`),

  listSeries: () => api.get<NightSeries[]>('/api/v1/nights/series'),
  listSeriesScheduleConflicts: (organizationId: string) =>
    api.get<{ conflicts: import('@/lib/nights/seriesScheduleConflict').SeriesScheduleConflict[] }>(
      `/api/v1/nights/series/schedule-conflicts?organization_id=${encodeURIComponent(organizationId)}`
    ),
  createSeries: (data: {
    organization_id: string;
    name: string;
    local_start_time: string;
    local_end_time: string;
    frequency: NightSeriesFrequency;
    weekday?: number;
    day_of_month?: number;
    occurs_on?: string;
    starts_on?: string;
    week_of_month?: number;
    waitlist_enabled?: boolean;
    visible_occurrence_count?: number;
    player_payments_enabled?: boolean;
    min_age?: number;
    max_age?: number;
    room_table_ids?: string[] | null;
    overlap_resolution?: SeriesOverlapResolution;
  }) => api.post<NightSeries>('/api/v1/nights/series', data),
  updateSeries: (
    id: string,
    data: Partial<NightSeries> & {
      room_table_ids?: string[] | null;
      overlap_resolution?: SeriesOverlapResolution;
    }
  ) =>
    api.patch<NightSeries>(`/api/v1/nights/series/${id}`, data),
  previewSeriesDeletion: (id: string) =>
    api.get<NightSeriesDeletionPreview>(`/api/v1/nights/series/${id}/deletion-preview`),
  deleteSeries: (id: string) => api.delete<void>(`/api/v1/nights/series/${id}`),
  listSeriesOccurrences: (seriesId: string) =>
    api.get<NightOccurrence[]>(`/api/v1/nights/series/${seriesId}/occurrences`),
  cancelOccurrence: (id: string) =>
    api.post<NightOccurrence>(`/api/v1/nights/occurrences/${id}/cancel`, {}),
  restoreOccurrence: (id: string) =>
    api.post<{ occurrence_id: string; skipped_table_ids: string[]; restored_booking_count: number }>(
      `/api/v1/nights/occurrences/${id}/restore`,
      {}
    ),
  listResourceBlocks: (occurrenceId: string) =>
    api.get<NightResourceBlock[]>(`/api/v1/nights/occurrences/${occurrenceId}/resource-blocks`),
  createResourceBlock: (
    occurrenceId: string,
    data: { venue_id?: string; room_id?: string; room_table_id?: string }
  ) =>
    api.post<{ block: NightResourceBlock; tables_cancelled: number }>(
      `/api/v1/nights/occurrences/${occurrenceId}/resource-blocks`,
      { occurrence_id: occurrenceId, ...data }
    ),
  deleteResourceBlock: (occurrenceId: string, blockId: string) =>
    api.delete<{
      tables_restored: number;
      restored_booking_count: number;
      skipped_table_ids: string[];
    }>(`/api/v1/nights/occurrences/${occurrenceId}/resource-blocks/${blockId}`),
  updateOccurrencePlayerVisibility: (
    occurrenceId: string,
    player_visibility: NightOccurrencePlayerVisibility
  ) =>
    api.patch<NightOccurrence>(
      `/api/v1/nights/occurrences/${occurrenceId}/player-visibility`,
      { player_visibility }
    ),

  listOpenOccurrences: (organizationId?: string) => {
    const q = organizationId
      ? `?organization_id=${encodeURIComponent(organizationId)}`
      : '';
    return api.get<NightOccurrence[]>(`/api/v1/nights/occurrences/open${q}`);
  },

  getTable: (nightTableId: string) =>
    api.get<NightTable>(`/api/v1/nights/tables/${nightTableId}`),

  getMyBooking: (nightTableId: string) =>
    api.get<NightBooking | null>(`/api/v1/nights/tables/${nightTableId}/my-booking`),
  listOccurrenceTables: (occurrenceId: string) =>
    api.get<NightTable[]>(`/api/v1/nights/occurrences/${occurrenceId}/tables`),
  takenTablesForOccurrence: (occurrenceId: string) =>
    api.get<{ room_table_ids: string[] }>(
      `/api/v1/nights/occurrences/${occurrenceId}/taken-tables`
    ),
  blockedResourcesForOccurrence: (occurrenceId: string) =>
    api.get<{
      venue_ids: string[];
      room_ids: string[];
      room_table_ids: string[];
    }>(`/api/v1/nights/occurrences/${occurrenceId}/blocked-resources`),

  searchGameSystems: (q: string) =>
    api.get<GameSystem[]>(`/api/v1/nights/game-systems?q=${encodeURIComponent(q)}`),
  createGameSystem: (name: string) =>
    api.post<GameSystem>('/api/v1/nights/game-systems', { name }),
  listAllGameSystems: () =>
    api.get<GameSystemAdmin[]>('/api/v1/nights/game-systems/all'),
  acceptGameSystemImageProposal: (proposalId: string) =>
    api.post<GameSystem>(
      `/api/v1/nights/game-systems/image-proposals/${proposalId}/accept`
    ),
  dismissGameSystemImageProposal: (proposalId: string) =>
    api.post<void>(
      `/api/v1/nights/game-systems/image-proposals/${proposalId}/dismiss`
    ),
  uploadGameSystemImage: (gameSystemId: string, file: File) => {
    const form = new FormData();
    form.append('file', file);
    return api.upload<GameSystem>(`/api/v1/nights/game-systems/${gameSystemId}/image`, form);
  },
  deleteGameSystemImage: (gameSystemId: string) =>
    api.delete<GameSystem>(`/api/v1/nights/game-systems/${gameSystemId}/image`),
  setGameSystemImageUrl: (gameSystemId: string, imageUrl: string | null) =>
    api.patch<GameSystem>(`/api/v1/nights/game-systems/${gameSystemId}/image-url`, {
      image_url: imageUrl,
    }),
  mergeGameSystems: (sourceId: string, targetId: string) =>
    api.post<GameSystem>('/api/v1/nights/game-systems/merge', {
      source_id: sourceId,
      target_id: targetId,
    }),

  uploadNightTableImage: (
    nightTableId: string,
    file: File,
    options?: { suggestAsDefault?: boolean }
  ) => {
    const form = new FormData();
    form.append('file', file);
    if (options?.suggestAsDefault) {
      form.append('suggest_as_default', 'true');
    }
    return api.upload<NightTable>(
      `/api/v1/nights/tables/${nightTableId}/image`,
      form
    );
  },
  deleteNightTableImage: (nightTableId: string) =>
    api.delete<NightTable>(`/api/v1/nights/tables/${nightTableId}/image`),
  setNightTableImageUrl: (
    nightTableId: string,
    imageUrl: string | null,
    options?: { suggestAsDefault?: boolean }
  ) =>
    api.patch<NightTable>(`/api/v1/nights/tables/${nightTableId}/image-url`, {
      image_url: imageUrl,
      suggest_as_default: Boolean(options?.suggestAsDefault),
    }),

  createTable: (data: {
    title: string;
    publish?: boolean;
    occurrence_id?: string;
    room_table_id?: string;
    game_system_name?: string;
    description?: string;
    language?: 'nl' | 'en';
    min_age?: number;
    max_age?: number;
    min_players?: number;
    max_players?: number;
    draft_roster_user_ids?: string[];
  }) => api.post<NightTable>('/api/v1/nights/tables', data),

  suggestTable: (data: {
    title: string;
    publish?: boolean;
    occurrence_id?: string;
    room_table_id?: string;
    game_system_name?: string;
    description?: string;
    language?: 'nl' | 'en';
    min_age?: number;
    max_age?: number;
    min_players?: number;
    max_players?: number;
    draft_roster_user_ids?: string[];
  }) => api.post<NightTable>('/api/v1/nights/tables', data),

  updateTable: (
    nightTableId: string,
    data: {
      title?: string;
      description?: string;
      game_system_name?: string;
      language?: 'nl' | 'en';
      min_age?: number | null;
      max_age?: number | null;
      min_players?: number | null;
      max_players?: number;
      occurrence_id?: string;
      room_table_id?: string;
      draft_roster_user_ids?: string[];
    }
  ) => api.patch<NightTable>(`/api/v1/nights/tables/${nightTableId}`, data),

  copyHistoryTable: (
    nightTableId: string,
    data: { occurrence_id: string; user_ids: string[] }
  ) =>
    api.post<NightTable>(`/api/v1/nights/history/tables/${nightTableId}/copy`, data),

  listEligiblePlayers: (organizationId: string, minAge?: number) => {
    const q = minAge != null ? `?min_age=${minAge}` : '';
    return api.get<NightTablePlayer[]>(
      `/api/v1/nights/organizations/${organizationId}/eligible-players${q}`
    );
  },

  adminRemoveBooking: (bookingId: string) =>
    api.post<NightBooking>(`/api/v1/nights/admin/bookings/${bookingId}/remove`, {}),

  publishTable: (nightTableId: string) =>
    api.post<NightTable>(`/api/v1/nights/tables/${nightTableId}/publish`, {}),

  cancelTable: (nightTableId: string) =>
    api.post<NightTable>(`/api/v1/nights/tables/${nightTableId}/cancel`, {}),

  restoreTable: (nightTableId: string) =>
    api.post<NightTable>(`/api/v1/nights/tables/${nightTableId}/restore`, {}),

  listAdminTables: (params?: {
    search?: string;
    status?: string;
    organization_id?: string;
    attention?: string;
    skip?: number;
    limit?: number;
    sort?: string;
  }) => {
    const q = new URLSearchParams();
    if (params?.search) q.set('search', params.search);
    if (params?.status) q.set('status', params.status);
    if (params?.organization_id) q.set('organization_id', params.organization_id);
    if (params?.attention) q.set('attention', params.attention);
    if (params?.skip !== undefined) q.set('skip', String(params.skip));
    if (params?.limit !== undefined) q.set('limit', String(params.limit));
    if (params?.sort) q.set('sort', params.sort);
    const suffix = q.toString() ? `?${q.toString()}` : '';
    return api.get<{ items: NightTableAdminRow[]; total: number }>(
      `/api/v1/nights/admin/tables${suffix}`
    );
  },

  listAdminTableBookings: (nightTableId: string) =>
    api.get<NightTableAdminBooking[]>(
      `/api/v1/nights/admin/tables/${nightTableId}/bookings`
    ),

  closeAdminTable: (
    nightTableId: string,
    payments: { booking_id: string; paid: boolean; no_show: boolean }[]
  ) =>
    api.post<NightTable>(`/api/v1/nights/admin/tables/${nightTableId}/close`, {
      payments,
    }),

  updateAdminTablePayments: (
    nightTableId: string,
    payments: { booking_id: string; paid: boolean; no_show: boolean }[]
  ) =>
    api.post<NightTable>(`/api/v1/nights/admin/tables/${nightTableId}/payments`, {
      payments,
    }),

  setAdminTableStatus: (nightTableId: string, status: string) =>
    api.post<NightTable>(`/api/v1/nights/admin/tables/${nightTableId}/status`, {
      status,
    }),

  listMyBookings: () => api.get<MyNightBooking[]>('/api/v1/nights/my-bookings'),

  listPlayedHistory: (params?: { skip?: number; limit?: number }) => {
    const q = new URLSearchParams();
    if (params?.skip !== undefined) q.set('skip', String(params.skip));
    if (params?.limit !== undefined) q.set('limit', String(params.limit));
    const suffix = q.toString() ? `?${q.toString()}` : '';
    return api.get<{ items: NightHistoryItem[]; total: number }>(
      `/api/v1/nights/history/played${suffix}`
    );
  },

  listHostedHistory: (params?: { skip?: number; limit?: number }) => {
    const q = new URLSearchParams();
    if (params?.skip !== undefined) q.set('skip', String(params.skip));
    if (params?.limit !== undefined) q.set('limit', String(params.limit));
    const suffix = q.toString() ? `?${q.toString()}` : '';
    return api.get<{ items: NightHistoryItem[]; total: number }>(
      `/api/v1/nights/history/hosted${suffix}`
    );
  },

  getHistoryDetail: (nightTableId: string) =>
    api.get<NightHistoryDetail>(`/api/v1/nights/history/tables/${nightTableId}`),

  getPaymentsNight: (organizationId: string, date?: string) => {
    const q = new URLSearchParams({ organization_id: organizationId });
    if (date) q.set('date', date);
    return api.get<NightPaymentsNight>(
      `/api/v1/nights/payments?${q.toString()}`
    );
  },

  collectorUpdateTablePayments: (
    nightTableId: string,
    payments: { booking_id: string; paid: boolean; no_show: boolean }[]
  ) =>
    api.post<NightPaymentsTableUpdate>(
      `/api/v1/nights/payments/tables/${nightTableId}`,
      { payments }
    ),

  listAdminHistory: (params?: {
    search?: string;
    organization_id?: string;
    game_system_id?: string;
    host_user_id?: string;
    date_from?: string;
    date_to?: string;
    status?: string;
    attention?: string;
    skip?: number;
    limit?: number;
    sort?: string;
  }) => {
    const q = new URLSearchParams();
    if (params?.search) q.set('search', params.search);
    if (params?.organization_id) q.set('organization_id', params.organization_id);
    if (params?.game_system_id) q.set('game_system_id', params.game_system_id);
    if (params?.host_user_id) q.set('host_user_id', params.host_user_id);
    if (params?.date_from) q.set('date_from', params.date_from);
    if (params?.date_to) q.set('date_to', params.date_to);
    if (params?.status) q.set('status', params.status);
    if (params?.attention) q.set('attention', params.attention);
    if (params?.skip !== undefined) q.set('skip', String(params.skip));
    if (params?.limit !== undefined) q.set('limit', String(params.limit));
    if (params?.sort) q.set('sort', params.sort);
    const suffix = q.toString() ? `?${q.toString()}` : '';
    return api.get<{ items: NightHistoryAdminRow[]; total: number }>(
      `/api/v1/nights/admin/history${suffix}`
    );
  },

  downloadAdminHistoryCsv: async (params?: {
    search?: string;
    organization_id?: string;
    game_system_id?: string;
    host_user_id?: string;
    date_from?: string;
    date_to?: string;
    status?: string;
    attention?: string;
    sort?: string;
  }): Promise<void> => {
    const q = new URLSearchParams({ format: 'csv' });
    if (params?.search) q.set('search', params.search);
    if (params?.organization_id) q.set('organization_id', params.organization_id);
    if (params?.game_system_id) q.set('game_system_id', params.game_system_id);
    if (params?.host_user_id) q.set('host_user_id', params.host_user_id);
    if (params?.date_from) q.set('date_from', params.date_from);
    if (params?.date_to) q.set('date_to', params.date_to);
    if (params?.status) q.set('status', params.status);
    if (params?.attention) q.set('attention', params.attention);
    if (params?.sort) q.set('sort', params.sort);
    await downloadApiCsv(`/api/v1/nights/admin/history?${q.toString()}`, 'sessions.csv');
  },

  bookTable: (nightTableId: string) =>
    api.post<NightBooking>(`/api/v1/nights/tables/${nightTableId}/bookings`, {}),
  cancelBooking: (bookingId: string) =>
    api.post<NightBooking>(`/api/v1/nights/bookings/${bookingId}/cancel`, {}),

  listAdminPaymentLog: (
    organizationId: string,
    params?: {
      date_from?: string;
      date_to?: string;
      search?: string;
      sort?: string;
      skip?: number;
      limit?: number;
    }
  ) => {
    const q = new URLSearchParams({ organization_id: organizationId });
    if (params?.date_from) q.set('date_from', params.date_from);
    if (params?.date_to) q.set('date_to', params.date_to);
    if (params?.search) q.set('search', params.search);
    if (params?.sort) q.set('sort', params.sort);
    if (params?.skip !== undefined) q.set('skip', String(params.skip));
    if (params?.limit !== undefined) q.set('limit', String(params.limit));
    return api.get<{ items: PaymentLogEntry[]; total: number }>(
      `/api/v1/nights/admin/payment-log?${q.toString()}`
    );
  },

  downloadAdminPaymentLogCsv: async (
    organizationId: string,
    params?: {
      date_from?: string;
      date_to?: string;
      search?: string;
      sort?: string;
    }
  ): Promise<void> => {
    const q = new URLSearchParams({ organization_id: organizationId, format: 'csv' });
    if (params?.date_from) q.set('date_from', params.date_from);
    if (params?.date_to) q.set('date_to', params.date_to);
    if (params?.search) q.set('search', params.search);
    if (params?.sort) q.set('sort', params.sort);
    await downloadApiCsv(`/api/v1/nights/admin/payment-log?${q.toString()}`, 'payment-log.csv');
  },

  listAdminSessionEvents: (
    organizationId: string,
    params?: {
      date_from?: string;
      date_to?: string;
      action?: string;
      search?: string;
      sort?: string;
      skip?: number;
      limit?: number;
    }
  ) => {
    const q = new URLSearchParams({ organization_id: organizationId });
    if (params?.date_from) q.set('date_from', params.date_from);
    if (params?.date_to) q.set('date_to', params.date_to);
    if (params?.action) q.set('action', params.action);
    if (params?.search) q.set('search', params.search);
    if (params?.sort) q.set('sort', params.sort);
    if (params?.skip !== undefined) q.set('skip', String(params.skip));
    if (params?.limit !== undefined) q.set('limit', String(params.limit));
    return api.get<{ items: SessionEventEntry[]; total: number }>(
      `/api/v1/nights/admin/session-events?${q.toString()}`
    );
  },

  getAdminSessionEventSummary: (
    organizationId: string,
    dateFrom?: string,
    dateTo?: string,
    search?: string
  ) => {
    const q = new URLSearchParams({
      organization_id: organizationId,
    });
    if (dateFrom) q.set('date_from', dateFrom);
    if (dateTo) q.set('date_to', dateTo);
    if (search) q.set('search', search);
    return api.get<SessionEventSummary>(
      `/api/v1/nights/admin/session-events/summary?${q.toString()}`
    );
  },

  downloadAdminSessionEventsCsv: async (
    organizationId: string,
    params?: {
      date_from?: string;
      date_to?: string;
      action?: string;
      search?: string;
      sort?: string;
    }
  ): Promise<void> => {
    const q = new URLSearchParams({ organization_id: organizationId, format: 'csv' });
    if (params?.date_from) q.set('date_from', params.date_from);
    if (params?.date_to) q.set('date_to', params.date_to);
    if (params?.action) q.set('action', params.action);
    if (params?.search) q.set('search', params.search);
    if (params?.sort) q.set('sort', params.sort);
    await downloadApiCsv(
      `/api/v1/nights/admin/session-events?${q.toString()}`,
      'session-events.csv'
    );
  },

  getDiscussion: (nightTableId: string) =>
    api.get<SessionDiscussion>(`/api/v1/nights/tables/${nightTableId}/discussion`),

  postDiscussion: (nightTableId: string, body: string) =>
    api.post<SessionDiscussionPost>(
      `/api/v1/nights/tables/${nightTableId}/discussion/posts`,
      { body }
    ),

  setDiscussionMute: (nightTableId: string, muted: boolean) =>
    api.put<SessionDiscussion>(
      `/api/v1/nights/tables/${nightTableId}/discussion/mute`,
      { muted }
    ),

  inviteCoGm: (nightTableId: string, userId: string) =>
    api.post<{ night_table_id: string; user_id: string; status: string }>(
      `/api/v1/nights/tables/${nightTableId}/co-gms`,
      { user_id: userId }
    ),

  acceptCoGm: (nightTableId: string, userId: string) =>
    api.post<NightTableCoGm>(
      `/api/v1/nights/tables/${nightTableId}/co-gms/${userId}/accept`,
      {}
    ),

  declineCoGm: (nightTableId: string, userId: string) =>
    api.post<void>(`/api/v1/nights/tables/${nightTableId}/co-gms/${userId}/decline`, {}),

  removeCoGm: (nightTableId: string, userId: string) =>
    api.delete<void>(`/api/v1/nights/tables/${nightTableId}/co-gms/${userId}`),

  listPendingCoGmInvites: () =>
  api.get<{ night_table_id: string; user_id: string; status: string; table_title?: string }[]>(
      '/api/v1/nights/me/pending-co-gm-invites'
    ),
};
