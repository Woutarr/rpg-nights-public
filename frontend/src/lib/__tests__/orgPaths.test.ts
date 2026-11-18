import { buildInviteRegisterPath, scopedPath } from '../orgPaths';

describe('orgPaths', () => {
  it('scopedPath prefixes organisation slug', () => {
    expect(scopedPath('leiden-rpg-nights', '/nights')).toBe(
      '/leiden-rpg-nights/nights'
    );
  });

  it('scopedPath leaves global paths unchanged', () => {
    expect(scopedPath(undefined, '/nights')).toBe('/nights');
  });

  it('buildInviteRegisterPath includes locale and slug', () => {
    expect(buildInviteRegisterPath('en', 'leiden-rpg-nights', 'http://localhost:3000')).toBe(
      'http://localhost:3000/en/leiden-rpg-nights/auth/register'
    );
  });
});