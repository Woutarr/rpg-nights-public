import { render, waitFor } from '@testing-library/react';
import { d20SvgDataUrl } from '@/lib/branding/orgDiceColor';
import { DEFAULT_FAVICON, OrgTabFavicon } from '../OrgTabFavicon';

const activeOrgMock = jest.fn();
const orgFromPathMock = jest.fn();

jest.mock('@/contexts/ActiveOrgContext', () => ({
  useActiveOrg: () => activeOrgMock(),
}));

jest.mock('@/hooks/useOrgFromPath', () => ({
  useOrgFromPath: () => orgFromPathMock(),
}));

function faviconHref(): string | null {
  return document.querySelector<HTMLLinkElement>('link[rel~="icon"]')?.getAttribute('href') ?? null;
}

describe('OrgTabFavicon', () => {
  beforeEach(() => {
    document.querySelectorAll('link[rel~="icon"]').forEach((el) => el.remove());
    activeOrgMock.mockReset();
    orgFromPathMock.mockReset();
    orgFromPathMock.mockReturnValue({ org: null, isResolving: false });
    activeOrgMock.mockReturnValue({ activeOrg: null });
  });

  it('sets favicon to org icon from path when present', async () => {
    orgFromPathMock.mockReturnValue({
      org: { icon_url: '/api/v1/media/path-org/content' },
      isResolving: false,
    });
    activeOrgMock.mockReturnValue({
      activeOrg: { icon_url: '/api/v1/media/active/content' },
    });

    render(<OrgTabFavicon />);

    await waitFor(() => {
      expect(faviconHref()).toBe('/api/v1/media/path-org/content');
    });
  });

  it('falls back to active org icon when path has no org', async () => {
    orgFromPathMock.mockReturnValue({ org: null, isResolving: false });
    activeOrgMock.mockReturnValue({
      activeOrg: { icon_url: '/api/v1/media/active/content' },
    });

    render(<OrgTabFavicon />);

    await waitFor(() => {
      expect(faviconHref()).toBe('/api/v1/media/active/content');
    });
  });

  it('restores default favicon when no org icon', async () => {
    render(<OrgTabFavicon />);

    await waitFor(() => {
      expect(faviconHref()).toBe(DEFAULT_FAVICON);
    });
  });

  it('uses coloured d20 data URL when org has id but no icon_url', async () => {
    const orgId = 'org-tab-no-upload-1111';
    activeOrgMock.mockReturnValue({
      activeOrg: { id: orgId, icon_url: null },
    });

    render(<OrgTabFavicon />);

    await waitFor(() => {
      expect(faviconHref()).toBe(d20SvgDataUrl(orgId));
    });
  });

  it('does not change favicon while path org is resolving', async () => {
    document.head.insertAdjacentHTML(
      'beforeend',
      '<link rel="icon" href="/api/v1/media/ssr/content" />'
    );
    orgFromPathMock.mockReturnValue({ org: null, isResolving: true });

    render(<OrgTabFavicon />);

    await waitFor(() => {
      expect(faviconHref()).toBe('/api/v1/media/ssr/content');
    });
  });
});