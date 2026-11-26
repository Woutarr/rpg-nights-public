import type { UserOrgMembership } from '@/lib/api/types';
import { resolvePostLoginPath } from '../loginRedirect';
import { ACTIVE_ORG_STORAGE_KEY } from '../activeOrgStorage';

const memberships: UserOrgMembership[] = [
  {
    organization_id: '1',
    organization_name: 'Alpha',
    organization_slug: 'alpha',
    role: 'MEMBER',
  },
  {
    organization_id: '2',
    organization_name: 'Beta',
    organization_slug: 'beta',
    role: 'MEMBER',
  },
];

describe('resolvePostLoginPath', () => {
  beforeEach(() => {
    localStorage.removeItem(ACTIVE_ORG_STORAGE_KEY);
  });

  it('redirects single-org users to their slug', () => {
    expect(
      resolvePostLoginPath([memberships[0]])
    ).toBe('/alpha/nights');
  });

  it('uses stored slug for multi-org users', () => {
    localStorage.setItem(ACTIVE_ORG_STORAGE_KEY, 'beta');
    expect(resolvePostLoginPath(memberships)).toBe('/beta/nights');
  });

  it('falls back to first membership', () => {
    expect(resolvePostLoginPath(memberships)).toBe('/alpha/nights');
  });
});