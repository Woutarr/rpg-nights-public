import { render, screen } from '@testing-library/react';
import { MessagingAttentionBanner } from '../MessagingAttentionBanner';
import { messagingApi } from '@/lib/api/endpoints/messaging';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string, values?: Record<string, string>) =>
    values ? `${key}:${values.org}` : key,
}));

jest.mock('@/i18n/routing', () => ({
  Link: ({ children }: { children: React.ReactNode }) => <a>{children}</a>,
}));

jest.mock('@/lib/api/endpoints/messaging', () => ({
  messagingApi: {
    listAttention: jest.fn(),
  },
}));

describe('MessagingAttentionBanner', () => {
  it('renders when attention items exist', async () => {
    (messagingApi.listAttention as jest.Mock).mockResolvedValue({
      data: [
        {
          organization_id: '1',
          organization_name: 'Club',
          organization_slug: 'club',
          channel: 'WHATSAPP',
          status: 'NEEDS_ATTENTION',
        },
      ],
    });
    render(<MessagingAttentionBanner />);
    expect(await screen.findByText('title')).toBeInTheDocument();
    expect(screen.getByText('item:Club')).toBeInTheDocument();
  });
});