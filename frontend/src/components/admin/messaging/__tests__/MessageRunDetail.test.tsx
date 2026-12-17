import { render, screen } from '@testing-library/react';
import { MessageRunDetail } from '../MessageRunDetail';
import type { MessageRun } from '@/lib/api/endpoints/messaging';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string, vars?: Record<string, unknown>) =>
    vars ? `${key}:${Object.values(vars).join('/')}` : key,
  useLocale: () => 'en',
}));

function run(overrides: Partial<MessageRun> = {}): MessageRun {
  return {
    id: 'r1',
    message_type: 'NEW_TABLES',
    channel: 'WHATSAPP',
    run_local_date: '2026-12-17',
    window_start: '2026-12-17T14:00:00Z',
    window_end: '2026-12-17T15:26:00Z',
    table_ids: [],
    outcome: 'SENT',
    error: null,
    created_at: '2026-12-17T15:26:00Z',
    parts: ['first part', 'second part', 'third part'],
    parts_sent: 3,
    attempts: 0,
    next_attempt_at: null,
    is_test: false,
    ...overrides,
  };
}

describe('MessageRunDetail', () => {
  it('shows every part of the message text', () => {
    render(<MessageRunDetail run={run()} timeZone="Europe/Amsterdam" onClose={jest.fn()} />);
    expect(screen.getByText('first part')).toBeInTheDocument();
    expect(screen.getByText('third part')).toBeInTheDocument();
  });

  it('shows how many parts were sent', () => {
    render(
      <MessageRunDetail run={run({ parts_sent: 2 })} timeZone="Europe/Amsterdam" onClose={jest.fn()} />
    );
    expect(screen.getByText('partsSent:2/3')).toBeInTheDocument();
  });

  it('labels test sends', () => {
    render(<MessageRunDetail run={run({ is_test: true })} timeZone="UTC" onClose={jest.fn()} />);
    expect(screen.getByText('testBadge')).toBeInTheDocument();
  });

  it('shows the full error', () => {
    render(
      <MessageRunDetail
        run={run({ outcome: 'FAILED', error: 'Webhook not found (deleted or invalid)' })}
        timeZone="UTC"
        onClose={jest.fn()}
      />
    );
    expect(screen.getByText('Webhook not found (deleted or invalid)')).toBeInTheDocument();
  });

  it('explains a run with no message text', () => {
    render(
      <MessageRunDetail
        run={run({ outcome: 'SKIPPED_CHANNEL', parts: [], parts_sent: 0, error: 'destination not configured' })}
        timeZone="UTC"
        onClose={jest.fn()}
      />
    );
    expect(screen.getByText('noMessageText')).toBeInTheDocument();
  });
});
