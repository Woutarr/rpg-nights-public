import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { RegisterForm } from '../RegisterForm';

// Mock useAuth
const mockRegister = jest.fn();
jest.mock('@/contexts/AuthContext', () => ({
  useAuth: () => ({
    register: mockRegister,
  }),
}));

jest.mock('@/lib/api/endpoints/organizations', () => ({
  organizationsApi: {
    listPublic: jest.fn().mockResolvedValue({
      data: [{ id: '1', name: 'Test Org', slug: 'test-org' }],
    }),
  },
}));

describe('RegisterForm', () => {
  beforeEach(() => {
    mockRegister.mockReset();
  });

  it('renders all form fields', () => {
    render(<RegisterForm />);
    expect(screen.getByLabelText('email')).toBeInTheDocument();
    expect(screen.getByLabelText('fullName')).toBeInTheDocument();
    expect(screen.getByLabelText('password')).toBeInTheDocument();
    expect(screen.getByLabelText('confirmPassword')).toBeInTheDocument();
  });

  it('shows organisation picker without slug text field', async () => {
    render(<RegisterForm />);
    expect(await screen.findByText('Test Org')).toBeInTheDocument();
    expect(screen.queryByLabelText('organizationSlug')).not.toBeInTheDocument();
  });

  it('renders privacy policy checkbox', () => {
    render(<RegisterForm />);
    expect(screen.getByRole('checkbox')).toBeInTheDocument();
    expect(screen.getByText('privacyConsent')).toBeInTheDocument();
  });

  it('renders submit button', () => {
    render(<RegisterForm />);
    expect(screen.getByRole('button', { name: 'registerButton' })).toBeInTheDocument();
  });

  it('shows password strength indicator when typing password', () => {
    render(<RegisterForm />);

    fireEvent.change(screen.getByLabelText('password'), {
      target: { value: 'weak' },
    });

    // Should show strength indicator (label varies based on strength)
    expect(screen.getByText(/passwordWeak|passwordMedium|passwordStrong/)).toBeInTheDocument();
  });

  it('calls register on valid form submission', async () => {
    mockRegister.mockResolvedValue({ success: true });

    render(<RegisterForm />);
    await screen.findByText('Test Org');

    fireEvent.change(screen.getByLabelText('email'), {
      target: { value: 'test@example.com' },
    });
    fireEvent.change(screen.getByLabelText('fullName'), {
      target: { value: 'John Doe' },
    });
    fireEvent.change(screen.getByLabelText('password'), {
      target: { value: 'securepassword123' },
    });
    fireEvent.change(screen.getByLabelText('confirmPassword'), {
      target: { value: 'securepassword123' },
    });
    fireEvent.change(screen.getByRole('combobox'), {
      target: { value: 'test-org' },
    });
    fireEvent.click(screen.getByRole('checkbox'));
    fireEvent.click(screen.getByRole('button', { name: 'registerButton' }));

    await waitFor(() => {
      expect(mockRegister).toHaveBeenCalledWith({
        email: 'test@example.com',
        password: 'securepassword123',
        full_name: 'John Doe',
        organization_slug: 'test-org',
        accept_privacy_policy: true,
      });
    });
  });

  it('uses fixed organisation slug on invite URLs', async () => {
    mockRegister.mockResolvedValue({ success: true });
    render(<RegisterForm organizationSlug="invite-org" />);

    fireEvent.change(screen.getByLabelText('email'), {
      target: { value: 'invite@example.com' },
    });
    fireEvent.change(screen.getByLabelText('password'), {
      target: { value: 'securepassword123' },
    });
    fireEvent.change(screen.getByLabelText('confirmPassword'), {
      target: { value: 'securepassword123' },
    });
    fireEvent.click(screen.getByRole('checkbox'));
    fireEvent.click(screen.getByRole('button', { name: 'registerButton' }));

    await waitFor(() => {
      expect(mockRegister).toHaveBeenCalledWith(
        expect.objectContaining({ organization_slug: 'invite-org' })
      );
    });
    expect(screen.queryByLabelText('organizationSlug')).not.toBeInTheDocument();
    expect(screen.queryByRole('combobox')).not.toBeInTheDocument();
  });

  it('shows success message on successful registration', async () => {
    mockRegister.mockResolvedValue({ success: true });

    render(<RegisterForm />);
    await screen.findByText('Test Org');

    fireEvent.change(screen.getByLabelText('email'), {
      target: { value: 'test@example.com' },
    });
    fireEvent.change(screen.getByLabelText('password'), {
      target: { value: 'securepassword123' },
    });
    fireEvent.change(screen.getByLabelText('confirmPassword'), {
      target: { value: 'securepassword123' },
    });
    fireEvent.change(screen.getByRole('combobox'), {
      target: { value: 'test-org' },
    });
    fireEvent.click(screen.getByRole('checkbox'));
    fireEvent.click(screen.getByRole('button', { name: 'registerButton' }));

    await waitFor(() => {
      // Shows email verification message (translation keys in tests)
      expect(screen.getByText('registrationSuccess')).toBeInTheDocument();
      expect(screen.getByText('checkYourEmail')).toBeInTheDocument();
    });
  });

  it('shows error when email already exists', async () => {
    mockRegister.mockResolvedValue({
      success: false,
      error: 'email already exists',
    });

    render(<RegisterForm />);
    await screen.findByText('Test Org');

    fireEvent.change(screen.getByLabelText('email'), {
      target: { value: 'existing@example.com' },
    });
    fireEvent.change(screen.getByLabelText('password'), {
      target: { value: 'securepassword123' },
    });
    fireEvent.change(screen.getByLabelText('confirmPassword'), {
      target: { value: 'securepassword123' },
    });
    fireEvent.change(screen.getByRole('combobox'), {
      target: { value: 'test-org' },
    });
    fireEvent.click(screen.getByRole('checkbox'));
    fireEvent.click(screen.getByRole('button', { name: 'registerButton' }));

    await waitFor(() => {
      expect(screen.getByText('emailExists')).toBeInTheDocument();
    });
  });
});