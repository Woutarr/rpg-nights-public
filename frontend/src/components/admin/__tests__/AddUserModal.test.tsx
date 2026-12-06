import { render, screen, fireEvent } from '@testing-library/react';
import { AddUserModal } from '../AddUserModal';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
  useLocale: () => 'en',
}));

jest.mock('@/lib/api/endpoints/admin', () => ({
  adminApi: {
    createUser: jest.fn().mockResolvedValue({ data: { id: '1' } }),
  },
}));

describe('AddUserModal', () => {
  it('requires email before submit', async () => {
    const onClose = jest.fn();
    render(
      <AddUserModal
        isOpen
        onClose={onClose}
        organizations={[]}
        onCreated={jest.fn()}
      />
    );
    fireEvent.click(screen.getByRole('button', { name: 'addUser' }));
    expect(screen.getByLabelText('email')).toHaveAttribute('aria-invalid', 'true');
    expect(screen.getByText('emailRequired')).toBeInTheDocument();
  });
});