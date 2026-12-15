import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { AddSuperAdminModal } from '../AddSuperAdminModal';
import { adminApi } from '@/lib/api/endpoints/admin';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
  useLocale: () => 'en',
}));

jest.mock('@/lib/api/endpoints/admin', () => ({
  adminApi: {
    createSuperAdmin: jest.fn(),
  },
}));

const mockCreate = adminApi.createSuperAdmin as jest.Mock;

function fill(label: string, value: string) {
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
}

describe('AddSuperAdminModal', () => {
  beforeEach(() => {
    mockCreate.mockReset();
  });

  it('requires an email before submitting', () => {
    render(<AddSuperAdminModal isOpen onClose={jest.fn()} onCreated={jest.fn()} />);
    fill('initialPassword', 'longenough1');
    fill('confirmPassword', 'longenough1');
    fireEvent.click(screen.getByRole('button', { name: 'addSuperAdmin' }));

    expect(screen.getByText('emailRequired')).toBeInTheDocument();
    expect(mockCreate).not.toHaveBeenCalled();
  });

  it('rejects a password shorter than 8 characters', () => {
    render(<AddSuperAdminModal isOpen onClose={jest.fn()} onCreated={jest.fn()} />);
    fill('email', 'new@example.com');
    fill('initialPassword', 'short');
    fill('confirmPassword', 'short');
    fireEvent.click(screen.getByRole('button', { name: 'addSuperAdmin' }));

    expect(screen.getByText('superAdminPasswordTooShort')).toBeInTheDocument();
    expect(mockCreate).not.toHaveBeenCalled();
  });

  it('rejects mismatched passwords', () => {
    render(<AddSuperAdminModal isOpen onClose={jest.fn()} onCreated={jest.fn()} />);
    fill('email', 'new@example.com');
    fill('initialPassword', 'longenough1');
    fill('confirmPassword', 'longenough2');
    fireEvent.click(screen.getByRole('button', { name: 'addSuperAdmin' }));

    expect(screen.getByText('superAdminPasswordMismatch')).toBeInTheDocument();
    expect(mockCreate).not.toHaveBeenCalled();
  });

  it('submits email, name and password, then closes and reports success', async () => {
    mockCreate.mockResolvedValue({ data: { id: '1' } });
    const onClose = jest.fn();
    const onCreated = jest.fn();
    render(<AddSuperAdminModal isOpen onClose={onClose} onCreated={onCreated} />);

    fill('email', ' new@example.com ');
    fill('name', 'New Admin');
    fill('initialPassword', 'longenough1');
    fill('confirmPassword', 'longenough1');
    fireEvent.click(screen.getByRole('button', { name: 'addSuperAdmin' }));

    await waitFor(() => expect(onCreated).toHaveBeenCalled());
    expect(mockCreate).toHaveBeenCalledWith({
      email: 'new@example.com',
      full_name: 'New Admin',
      locale: 'en',
      password: 'longenough1',
    });
    expect(onClose).toHaveBeenCalled();
  });

  it('shows the server error and stays open when creation fails', async () => {
    mockCreate.mockResolvedValue({ error: { message: 'Email already registered' } });
    const onClose = jest.fn();
    const onCreated = jest.fn();
    render(<AddSuperAdminModal isOpen onClose={onClose} onCreated={onCreated} />);

    fill('email', 'taken@example.com');
    fill('initialPassword', 'longenough1');
    fill('confirmPassword', 'longenough1');
    fireEvent.click(screen.getByRole('button', { name: 'addSuperAdmin' }));

    expect(await screen.findByText('Email already registered')).toBeInTheDocument();
    expect(screen.getByLabelText('email')).toHaveAttribute('aria-invalid', 'true');
    expect(onCreated).not.toHaveBeenCalled();
    expect(onClose).not.toHaveBeenCalled();
  });
});
