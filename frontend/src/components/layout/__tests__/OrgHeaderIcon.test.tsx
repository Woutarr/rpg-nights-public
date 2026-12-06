import { render, screen } from '@testing-library/react';
import { OrgHeaderIcon } from '../OrgHeaderIcon';

describe('OrgHeaderIcon', () => {
  it('renders a fixed 40×40 image', () => {
    render(<OrgHeaderIcon src="/api/v1/media/x/content" alt="Acme" />);
    const img = screen.getByRole('img', { name: 'Acme' });
    expect(img).toHaveAttribute('width', '40');
    expect(img).toHaveAttribute('height', '40');
    expect(img).toHaveClass('h-10', 'w-10', 'shrink-0', 'rounded-md', 'object-contain');
  });
});