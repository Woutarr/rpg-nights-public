import { fireEvent, render, screen } from '@testing-library/react';
import { UserMenu } from '../UserMenu';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
}));

jest.mock('@/i18n/routing', () => ({
  Link: ({ children, href, onClick }: { children: React.ReactNode; href: string; onClick?: () => void }) => (
    <a href={href} onClick={onClick}>
      {children}
    </a>
  ),
  usePathname: () => '/nights',
}));

jest.mock('../ThemeToggle', () => ({ ThemeToggle: () => <span data-testid="theme-toggle" /> }));
jest.mock('../LanguageSwitcher', () => ({ LanguageSwitcher: () => <span data-testid="language-switcher" /> }));
jest.mock('@/components/ui/UserAvatar', () => ({ UserAvatar: () => <span data-testid="avatar" /> }));

describe('UserMenu', () => {
  it('is closed by default and opens on click', () => {
    render(<UserMenu name="Player One" email="p1@example.com" onLogout={jest.fn()} />);
    const trigger = screen.getByRole('button', { name: 'accountMenu' });
    expect(trigger).toHaveAttribute('aria-expanded', 'false');
    expect(screen.queryByText('settings')).not.toBeInTheDocument();

    fireEvent.click(trigger);
    expect(trigger).toHaveAttribute('aria-expanded', 'true');
    expect(screen.getByText('p1@example.com')).toBeInTheDocument();
    expect(screen.getByTestId('theme-toggle')).toBeInTheDocument();
    expect(screen.getByTestId('language-switcher')).toBeInTheDocument();
  });

  it('closes on Escape and on outside click', () => {
    render(
      <div>
        <p>outside</p>
        <UserMenu name="Player One" onLogout={jest.fn()} />
      </div>
    );
    const trigger = screen.getByRole('button', { name: 'accountMenu' });
    fireEvent.click(trigger);
    fireEvent.keyDown(document, { key: 'Escape' });
    expect(screen.queryByText('logout')).not.toBeInTheDocument();

    fireEvent.click(trigger);
    fireEvent.mouseDown(screen.getByText('outside'));
    expect(screen.queryByText('logout')).not.toBeInTheDocument();
  });

  it('calls onLogout and closes', () => {
    const onLogout = jest.fn();
    render(<UserMenu name="Player One" onLogout={onLogout} />);
    fireEvent.click(screen.getByRole('button', { name: 'accountMenu' }));
    fireEvent.click(screen.getByRole('button', { name: 'logout' }));
    expect(onLogout).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole('button', { name: 'logout' })).not.toBeInTheDocument();
  });
});
