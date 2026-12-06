export type PasswordCodeFieldErrors = {
  password?: string;
  code?: string;
  form?: string;
};

export function mapPasswordOrCodeError(message: string): PasswordCodeFieldErrors {
  const lower = message.toLowerCase();
  if (lower.includes('password') && lower.includes('incorrect')) {
    return { password: message };
  }
  if (
    lower.includes('code') ||
    lower.includes('totp') ||
    lower.includes('token') ||
    lower.includes('invalid')
  ) {
    return { code: message };
  }
  return { form: message };
}

export function mapEmailFieldError(message: string): { email?: string; form?: string } {
  const lower = message.toLowerCase();
  if (lower.includes('email') && (lower.includes('exist') || lower.includes('in use') || lower.includes('registered'))) {
    return { email: message };
  }
  if (lower.includes('already in use')) {
    return { email: message };
  }
  return { form: message };
}