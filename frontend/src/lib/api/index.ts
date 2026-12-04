/**
 * API client exports.
 */

export { api, getAccessToken, setAccessToken } from './client';
export * from './types';
export { authApi } from './endpoints/auth';
export { userApi } from './endpoints/user';
export { adminApi } from './endpoints/admin';
export { nightsApi } from './endpoints/nights';
export type {
  OrganizationSummary,
  Venue,
  Room,
  RoomTable,
  NightOccurrence,
  NightOccurrencePlayerVisibility,
  NightResourceBlock,
  NightSeries,
  NightSeriesFrequency,
  GameSystem,
  NightTable,
  NightBooking,
  NightTableParticipant,
  NightTableAdminRow,
  NightTableAdminBooking,
} from './endpoints/nights';
export { organizationsApi } from './endpoints/organizations';
export { messagingApi } from './endpoints/messaging';