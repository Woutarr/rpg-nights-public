import { render, screen } from '@testing-library/react';
import { NightTableCard } from '../NightTableCard';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string, values?: Record<string, unknown>) => {
    if (key === 'seats') return `${values?.confirmed}/${values?.max} seats`;
    if (key === 'waitlistCount') return `${values?.count} on the waitlist`;
    return key;
  },
}));

jest.mock('@/i18n/routing', () => ({
  Link: ({
    children,
    href,
    ...rest
  }: {
    children: React.ReactNode;
    href: string;
    'aria-label'?: string;
  }) => (
    <a href={href} {...rest}>
      {children}
    </a>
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
  it('wraps the card in a single link to table detail', () => {
    render(<NightTableCard table={baseTable} />);
    const links = screen.getAllByRole('link');
    expect(links).toHaveLength(1);
    expect(links[0]).toHaveAttribute('href', '/nights/tables/abc');
    expect(links[0]).toHaveAttribute('aria-label', 'Curse of Strahd');
    expect(screen.getByText(/Hall · Basement · T1/)).toBeInTheDocument();
    expect(screen.queryByText('viewTable')).not.toBeInTheDocument();
  });

  it('shows game system image when URL is set', () => {
    render(
      <NightTableCard
        table={{
          ...baseTable,
          game_system_image_url: '/api/v1/media/abc/content',
        }}
      />
    );
    expect(document.querySelector('img')).not.toBeInTheDocument();
    expect(screen.getByText('D&D')).toBeInTheDocument();
  });

  it('prefers cover image over system image', () => {
    render(
      <NightTableCard
        table={{
          ...baseTable,
          game_system_image_url: '/game-systems/dnd.png',
          cover_image_url: '/api/v1/media/table-cover/content',
        }}
      />
    );
    const img = document.querySelector('img');
    expect(img).toHaveAttribute('src', '/api/v1/media/table-cover/content');
  });

  it('does not render system image without URL', () => {
    const { container } = render(<NightTableCard table={baseTable} />);
    expect(container.querySelector('img')).not.toBeInTheDocument();
    expect(screen.getByText('D&D')).toBeInTheDocument();
  });

  it('shows waitlist count when people are waiting', () => {
    render(<NightTableCard table={{ ...baseTable, waitlist_count: 2 }} />);
    expect(screen.getByText(/2 on the waitlist/)).toBeInTheDocument();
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
