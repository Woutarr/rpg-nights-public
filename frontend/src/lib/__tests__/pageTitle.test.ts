import { formatDocumentTitle, pageTitleKey, stripOrgSlug } from '../pageTitle';

describe('stripOrgSlug', () => {
  it('removes a leading org slug', () => {
    expect(stripOrgSlug('/leiden-rpg-nights/nights')).toBe('/nights');
  });
  it('keeps reserved app routes', () => {
    expect(stripOrgSlug('/admin/sessions')).toBe('/admin/sessions');
    expect(stripOrgSlug('/payments')).toBe('/payments');
  });
});

describe('pageTitleKey', () => {
  it.each([
    ['/nights', 'Nights', 'title'],
    ['/club/nights', 'Nights', 'title'],
    ['/club/nights/suggest', 'Nights', 'suggestTable'],
    ['/nights/tables/abc', 'NightTable', 'title'],
    ['/club/nights/tables/abc/edit', 'NightTable', 'editTable'],
    ['/admin', 'SuperAdmin', 'dashboard'],
    ['/admin/sessions', 'SuperAdmin', 'sessionsNav'],
    ['/admin/organization', 'SuperAdmin', 'orgSettingsNav'],
    ['/admin/organizations', 'SuperAdmin', 'organizationsNav'],
    ['/admin/messaging/messages/digest', 'SuperAdmin', 'messagingMessagesNav'],
    ['/club/auth/login', 'Auth', 'loginTitle'],
    ['/my/history', 'MyHistory', 'title'],
    ['/my/settings', 'Settings', 'title'],
    ['/payments', 'Payments', 'title'],
  ])('%s → %s.%s', (path, namespace, key) => {
    expect(pageTitleKey(path)).toEqual({ namespace, key });
  });

  it('returns null for home and org landing pages', () => {
    expect(pageTitleKey('/')).toBeNull();
    expect(pageTitleKey('/club')).toBeNull();
  });
});

describe('formatDocumentTitle', () => {
  it('joins page and brand', () => {
    expect(formatDocumentTitle('Game nights', 'Leiden RPG Nights')).toBe('Game nights · Leiden RPG Nights');
  });
  it('falls back to the brand', () => {
    expect(formatDocumentTitle(null, 'RPG Nights')).toBe('RPG Nights');
  });
});
