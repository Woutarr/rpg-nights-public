/** App name used as the browser tab suffix when no organisation is in context. */
export const APP_NAME = 'RPG Nights';

export interface PageTitleKey {
  namespace: string;
  key: string;
}

const RESERVED_FIRST_SEGMENTS = new Set(['admin', 'auth', 'nights', 'my', 'privacy', 'payments']);

/** Exact-path routes (after locale and optional org slug are stripped). Longest prefixes first. */
const ROUTE_TITLES: Array<[string, PageTitleKey]> = [
  ['/admin/messaging/channels', { namespace: 'SuperAdmin', key: 'messagingChannelsNav' }],
  ['/admin/messaging/messages', { namespace: 'SuperAdmin', key: 'messagingMessagesNav' }],
  ['/admin/messaging-overview', { namespace: 'SuperAdmin', key: 'messagingOverviewNav' }],
  ['/admin/messaging', { namespace: 'SuperAdmin', key: 'messagingNav' }],
  ['/admin/sessions', { namespace: 'SuperAdmin', key: 'sessionsNav' }],
  ['/admin/history', { namespace: 'SuperAdmin', key: 'sessionsNav' }],
  ['/admin/night-series', { namespace: 'SuperAdmin', key: 'nightSeries' }],
  ['/admin/venues', { namespace: 'SuperAdmin', key: 'venues' }],
  ['/admin/members', { namespace: 'SuperAdmin', key: 'membersNav' }],
  ['/admin/credits', { namespace: 'SuperAdmin', key: 'creditsNav' }],
  ['/admin/organization', { namespace: 'SuperAdmin', key: 'orgSettingsNav' }],
  ['/admin/organizations', { namespace: 'SuperAdmin', key: 'organizationsNav' }],
  ['/admin/payment-log', { namespace: 'SuperAdmin', key: 'paymentLogNav' }],
  ['/admin/session-log', { namespace: 'SuperAdmin', key: 'sessionLogNav' }],
  ['/admin/email-log', { namespace: 'SuperAdmin', key: 'emailLogNav' }],
  ['/admin/activity', { namespace: 'SuperAdmin', key: 'activityNav' }],
  ['/admin/platform-activity', { namespace: 'SuperAdmin', key: 'platformActivityNav' }],
  ['/admin/users', { namespace: 'SuperAdmin', key: 'users' }],
  ['/admin/game-systems', { namespace: 'SuperAdmin', key: 'gameSystems' }],
  ['/admin', { namespace: 'SuperAdmin', key: 'dashboard' }],
  ['/auth/login', { namespace: 'Auth', key: 'loginTitle' }],
  ['/auth/register', { namespace: 'Auth', key: 'registerTitle' }],
  ['/auth/forgot-password', { namespace: 'Auth', key: 'forgotPasswordTitle' }],
  ['/auth/reset-password', { namespace: 'Auth', key: 'resetPasswordTitle' }],
  ['/auth/accept-invite', { namespace: 'Auth', key: 'acceptInviteTitle' }],
  ['/nights/suggest', { namespace: 'Nights', key: 'suggestTable' }],
  ['/nights', { namespace: 'Nights', key: 'title' }],
  ['/my/history', { namespace: 'MyHistory', key: 'title' }],
  ['/my/bookings', { namespace: 'MyHistory', key: 'title' }],
  ['/my/credits', { namespace: 'MyCredits', key: 'title' }],
  ['/my/settings', { namespace: 'Settings', key: 'title' }],
  ['/payments', { namespace: 'Payments', key: 'title' }],
  ['/privacy', { namespace: 'Privacy', key: 'title' }],
];

const TABLE_EDIT = /^\/nights\/tables\/[^/]+\/edit$/;
const TABLE_DETAIL = /^\/nights\/tables\/[^/]+$/;

/** Strip an org slug (first segment that is not a reserved app route). Pathname must be locale-free. */
export function stripOrgSlug(pathname: string): string {
  const segments = pathname.split('/').filter(Boolean);
  if (segments.length && !RESERVED_FIRST_SEGMENTS.has(segments[0])) {
    segments.shift();
  }
  return '/' + segments.join('/');
}

/**
 * Map a locale-free pathname to the translation key of its page title.
 * Returns null for the home page and unknown routes (tab shows the brand only).
 */
export function pageTitleKey(pathname: string): PageTitleKey | null {
  const path = stripOrgSlug(pathname).replace(/\/+$/, '') || '/';
  if (TABLE_EDIT.test(path)) return { namespace: 'NightTable', key: 'editTable' };
  if (TABLE_DETAIL.test(path)) return { namespace: 'NightTable', key: 'title' };
  for (const [route, titleKey] of ROUTE_TITLES) {
    if (path === route || path.startsWith(route + '/')) return titleKey;
  }
  return null;
}

/** Compose the tab title: "Page · Brand", or just the brand. */
export function formatDocumentTitle(page: string | null | undefined, brand: string): string {
  return page ? `${page} · ${brand}` : brand;
}
