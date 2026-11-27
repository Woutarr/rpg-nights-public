import { orgSlugFromPathname, pathWithOrgSlug } from '../pathOrg';

describe('pathOrg', () => {
  it('detects organisation slug in pathname', () => {
    expect(orgSlugFromPathname('/leiden/nights')).toBe('leiden');
    expect(orgSlugFromPathname('/nights')).toBeNull();
    expect(orgSlugFromPathname('/admin/sessions')).toBeNull();
  });

  it('replaces organisation slug on scoped routes', () => {
    expect(pathWithOrgSlug('/leiden/nights', 'rotterdam')).toBe('/rotterdam/nights');
  });

  it('prefixes unscoped nights path', () => {
    expect(pathWithOrgSlug('/nights', 'leiden')).toBe('/leiden/nights');
  });

  it('does not prefix admin routes when selecting an org', () => {
    expect(pathWithOrgSlug('/admin/messaging', 'leiden-rpg-nights')).toBe('/admin/messaging');
  });

  it('strips slug when switching to all orgs', () => {
    expect(pathWithOrgSlug('/leiden/nights', null)).toBe('/nights');
  });
});