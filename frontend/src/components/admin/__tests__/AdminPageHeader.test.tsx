import { render, screen } from '@testing-library/react';
import { AdminPageHeader } from '../AdminPageHeader';

describe('AdminPageHeader', () => {
  it('renders title and description', () => {
    render(<AdminPageHeader title="Users" description="Manage accounts" />);
    expect(screen.getByRole('heading', { name: 'Users' })).toBeInTheDocument();
    expect(screen.getByText('Manage accounts')).toBeInTheDocument();
  });

  it('renders actions slot', () => {
    render(
      <AdminPageHeader title="Venues" actions={<button type="button">Add</button>} />
    );
    expect(screen.getByRole('button', { name: 'Add' })).toBeInTheDocument();
  });
});