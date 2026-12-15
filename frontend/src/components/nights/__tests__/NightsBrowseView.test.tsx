import { render, screen } from '@testing-library/react';
import { NightsBrowseView } from '../NightsBrowseView';

const mockNightsApi = {
  listNightOrganizers: jest.fn(),
  listHostOrganizers: jest.fn(),
  listOpenOccurrences: jest.fn(),
  listOccurrenceTables: jest.fn(),
};

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
  useLocale: () => 'en',
}));

jest.mock('@/i18n/routing', () => ({
  Link: ({ children, href }: { children: React.ReactNode; href: string }) => <a href={href}>{children}</a>,
}));

jest.mock('@/lib/api', () => ({
  get nightsApi() {
    return mockNightsApi;
  },
}));

jest.mock('@/contexts/AuthContext', () => ({
  useAuth: jest.fn(),
}));

jest.mock('@/components/nights/NightTableCard', () => ({
  NightTableCard: ({ table }: { table: { title: string } }) => <div>{table.title}</div>,
}));

import { useAuth } from '@/contexts/AuthContext';

const ORG_ID = 'org-1';
const OCC = {
  id: 'occ-1',
  starts_at: '2026-12-16T18:00:00Z',
  organization_timezone: 'Europe/Amsterdam',
};

function setup({ canHost, tables }: { canHost: boolean; tables: Array<{ id: string; title: string }> }) {
  (useAuth as jest.Mock).mockReturnValue({
    isAuthenticated: true,
    user: { id: 'u1', global_role: 'USER' },
  });
  mockNightsApi.listNightOrganizers.mockResolvedValue({ data: [{ id: ORG_ID, name: 'Club' }] });
  mockNightsApi.listHostOrganizers.mockResolvedValue({ data: canHost ? [{ id: ORG_ID }] : [] });
  mockNightsApi.listOpenOccurrences.mockResolvedValue({ data: [OCC] });
  mockNightsApi.listOccurrenceTables.mockResolvedValue({ data: tables });
}

describe('NightsBrowseView empty states', () => {
  beforeEach(() => jest.clearAllMocks());

  it('says the night has no tables yet instead of claiming there are no nights', async () => {
    setup({ canHost: false, tables: [] });
    render(<NightsBrowseView fixedOrganizationId={ORG_ID} orgSlug="club" />);

    expect(await screen.findByText('noTablesTitle')).toBeInTheDocument();
    expect(screen.getByText('noTablesPlayerHint')).toBeInTheDocument();
    expect(screen.queryByText('noOccurrences')).not.toBeInTheDocument();
  });

  it('offers hosts a call to action to host a table on that night', async () => {
    setup({ canHost: true, tables: [] });
    render(<NightsBrowseView fixedOrganizationId={ORG_ID} orgSlug="club" />);

    expect(await screen.findByText('noTablesHostHint')).toBeInTheDocument();
    const ctas = screen.getAllByRole('link', { name: 'suggestTable' });
    expect(ctas.length).toBe(2);
    expect(ctas[1]).toHaveAttribute('href', expect.stringContaining('occurrenceId=occ-1'));
  });

  it('shows table cards and no empty state when tables exist', async () => {
    setup({ canHost: false, tables: [{ id: 't1', title: 'Curse of Strahd' }] });
    render(<NightsBrowseView fixedOrganizationId={ORG_ID} orgSlug="club" />);

    expect(await screen.findByText('Curse of Strahd')).toBeInTheDocument();
    expect(screen.queryByText('noTablesTitle')).not.toBeInTheDocument();
  });
});
