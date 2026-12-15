import { render } from '@testing-library/react';
import { DocumentTitle, usePageTitle } from '../DocumentTitle';

let mockPathname = '/club/nights';
let mockOrgFromPath: { name: string } | null = { name: 'Leiden RPG Nights' };
let mockActiveOrg: { name: string } | null = null;

jest.mock('next-intl', () => {
  const t = (key: string) => `t:${key}`;
  t.has = (key: string) => key !== 'Missing.key';
  return { useTranslations: () => t };
});

jest.mock('@/i18n/routing', () => ({
  usePathname: () => mockPathname,
}));

jest.mock('@/contexts/ActiveOrgContext', () => ({
  useActiveOrg: () => ({ activeOrg: mockActiveOrg }),
}));

jest.mock('@/hooks/useOrgFromPath', () => ({
  useOrgFromPath: () => ({ org: mockOrgFromPath, isResolving: false }),
}));

function TablePage({ title }: { title: string | null }) {
  usePageTitle(title);
  return null;
}

describe('DocumentTitle', () => {
  beforeEach(() => {
    mockPathname = '/club/nights';
    mockOrgFromPath = { name: 'Leiden RPG Nights' };
    mockActiveOrg = null;
    document.title = '';
  });

  it('uses the page title and the org from the URL', () => {
    render(<DocumentTitle />);
    expect(document.title).toBe('t:Nights.title · Leiden RPG Nights');
  });

  it('falls back to the active org, then the app name', () => {
    mockPathname = '/my/history';
    mockOrgFromPath = null;
    mockActiveOrg = { name: 'Haagse Spelavond' };
    const { rerender } = render(<DocumentTitle />);
    expect(document.title).toBe('t:MyHistory.title · Haagse Spelavond');

    mockActiveOrg = null;
    rerender(<DocumentTitle />);
    expect(document.title).toBe('t:MyHistory.title · RPG Nights');
  });

  it('shows only the brand on the home page', () => {
    mockPathname = '/';
    mockOrgFromPath = null;
    render(<DocumentTitle />);
    expect(document.title).toBe('RPG Nights');
  });

  it('lets a page override the title with its own name', () => {
    mockPathname = '/club/nights/tables/abc';
    const { rerender } = render(
      <>
        <DocumentTitle />
        <TablePage title={null} />
      </>
    );
    expect(document.title).toBe('t:NightTable.title · Leiden RPG Nights');
    rerender(
      <>
        <DocumentTitle />
        <TablePage title="Curse of Strahd" />
      </>
    );
    expect(document.title).toBe('Curse of Strahd · Leiden RPG Nights');
  });
});
