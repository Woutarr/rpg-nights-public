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
  NightSeriesDeletionPreview,
  NightSeriesFrequency,
  GameSystem,
  GameSystemAdmin,
  GameSystemImageProposal,
  NightTable,
  NightBooking,
  NightTableParticipant,
  NightTableAdminRow,
  NightTableAdminBooking,
  SessionDiscussion,
  SessionDiscussionPost,
} from './endpoints/nights';
export { organizationsApi } from './endpoints/organizations';
export { messagingApi } from './endpoints/messaging';
