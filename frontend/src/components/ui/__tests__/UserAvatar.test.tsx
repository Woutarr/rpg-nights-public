import { render, screen } from '@testing-library/react';
import { UserAvatar } from '../UserAvatar';

describe('UserAvatar', () => {
  it('renders initials when no image', () => {
    render(<UserAvatar name="Ada Lovelace" />);
    expect(screen.getByText('AL')).toBeInTheDocument();
  });

  it('renders gravatar or upload url when provided', () => {
    render(
      <UserAvatar
        src="https://www.gravatar.com/avatar/abc?s=128"
        name="Ada"
      />
    );
    const img = screen.getByRole('img', { name: 'Ada' });
    expect(img).toHaveAttribute('src', 'https://www.gravatar.com/avatar/abc?s=128');
  });
});