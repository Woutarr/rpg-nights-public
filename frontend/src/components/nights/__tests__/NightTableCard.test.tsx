import { render, screen } from '@testing-library/react';
import { NightTableCard } from '../NightTableCard';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string, values?: Record<string, unknown>) => {
    if (key === 'seats') return `${values?.confirmed}/${values?.max} seats`;
    return key;
  },
}));

jest.mock('@/i18n/routing', () => ({
  Link: ({ children, href }: { children: React.ReactNode; href: string }) => (
    <a href={href}>{children}</a>
  ),
}));

const baseTable = {
  id: 'abc',
  occurrence_id: 'o1',
  room_table_id: 'r1',
  game_system_id: 'g1',
  game_system_name: 'D&D',
  created_by_user_id: 'u1',
  title: 'Curse of Strahd',
  language: 'en',
  max_players: 5,
  status: 'PUBLISHED',
  confirmed_count: 2,
  waitlist_count: 0,
  venue_path: 'Hall · Basement · T1',
};

describe('NightTableCard', () => {
  it('links to table detail', () => {
    render(<NightTableCard table={baseTable} />);
    expect(screen.getByRole('link', { name: 'Curse of Strahd' })).toHaveAttribute(
      'href',
      '/nights/tables/abc'
    );
    expect(screen.getByText(/Hall · Basement · T1/)).toBeInTheDocument();
  });

  it('shows roster only when authenticated', () => {
    const withRoster = {
      ...baseTable,
      host: { user_id: 'u1', display_name: 'Alice GM' },
      confirmed_players: [{ user_id: 'u2', display_name: 'Bob' }],
    };
    const { rerender } = render(<NightTableCard table={withRoster} isAuthenticated={false} />);
    expect(screen.queryByText('Alice GM')).not.toBeInTheDocument();

    rerender(<NightTableCard table={withRoster} isAuthenticated />);
    expect(screen.getByText('Alice GM')).toBeInTheDocument();
    expect(screen.getByText('Bob')).toBeInTheDocument();
  });
});
