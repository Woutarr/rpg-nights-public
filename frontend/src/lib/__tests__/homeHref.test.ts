import { resolveHomeHref } from '../homeHref';

describe('resolveHomeHref', () => {
  it('returns root for guests', () => {
    expect(
      resolveHomeHref({
        isAuthenticated: false,
        activeOrgSlug: 'leiden-rpg-nights',
      })
    ).toBe('/');
  });

  it('returns admin for super admins', () => {
    expect(
      resolveHomeHref({
        isAuthenticated: true,
        globalRole: 'SUPER_ADMIN',
        activeOrgSlug: 'leiden-rpg-nights',
      })
    ).toBe('/admin');
  });

  it('returns org nights for signed-in members with active org', () => {
    expect(
      resolveHomeHref({
        isAuthenticated: true,
        globalRole: 'USER',
        activeOrgSlug: 'leiden-rpg-nights',
      })
    ).toBe('/leiden-rpg-nights/nights');
  });

  it('uses path org when active org slug is missing', () => {
    expect(
      resolveHomeHref({
        isAuthenticated: true,
        globalRole: 'USER',
        orgSlugFromPath: 'alpha',
      })
    ).toBe('/alpha/nights');
  });

  it('falls back to /nights when signed in without org context', () => {
    expect(
      resolveHomeHref({
        isAuthenticated: true,
        globalRole: 'USER',
      })
    ).toBe('/nights');
  });
});