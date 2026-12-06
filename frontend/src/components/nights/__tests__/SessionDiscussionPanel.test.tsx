import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import { SessionDiscussionPanel } from '../SessionDiscussionPanel';
import { nightsApi } from '@/lib/api';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
  useLocale: () => 'en',
}));

jest.mock('@/contexts/AuthContext', () => ({
  useAuth: () => ({
    user: { id: 'user-me' },
    isAuthenticated: true,
    isLoading: false,
  }),
}));

jest.mock('@/lib/api', () => ({
  nightsApi: {
    getDiscussion: jest.fn(),
    postDiscussion: jest.fn(),
    setDiscussionMute: jest.fn(),
  },
}));

const mockedApi = nightsApi as jest.Mocked<typeof nightsApi>;

const baseThread = {
  night_table_id: 'table-1',
  posts: [] as Array<{
    id: string;
    night_table_id: string;
    author_user_id: string;
    author_display_name: string;
    author_avatar_url: string | null;
    body: string;
    created_at: string;
  }>,
  can_post: true,
  read_only: false,
  discussion_email_muted: false,
  can_access: true,
};

describe('SessionDiscussionPanel', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockedApi.getDiscussion.mockResolvedValue({
      data: {
        ...baseThread,
        posts: [
          {
            id: 'p1',
            night_table_id: 'table-1',
            author_user_id: 'user-me',
            author_display_name: 'Me',
            author_avatar_url: null,
            body: 'My message',
            created_at: '2026-06-15T10:00:00Z',
          },
          {
            id: 'p2',
            night_table_id: 'table-1',
            author_user_id: 'user-other',
            author_display_name: 'Other',
            author_avatar_url: null,
            body: 'Their message',
            created_at: '2026-06-15T10:01:00Z',
          },
        ],
      },
      error: null,
    });
  });

  it('places discussion email opt-in in the chat header', async () => {
    render(<SessionDiscussionPanel nightTableId="table-1" />);
    await waitFor(() => {
      expect(screen.getByTestId('discussion-chat-header')).toBeInTheDocument();
    });
    const header = screen.getByTestId('discussion-chat-header');
    expect(header).toContainElement(screen.getByLabelText('discussionEmailOptIn'));
  });

  it('aligns own messages on the end and others on the start', async () => {
    render(<SessionDiscussionPanel nightTableId="table-1" />);
    await waitFor(() => {
      expect(screen.getByText('My message')).toBeInTheDocument();
    });
    expect(screen.getByTestId('discussion-message-own')).toBeInTheDocument();
    expect(screen.getByTestId('discussion-message-other')).toBeInTheDocument();
  });

  it('shows post error when send fails', async () => {
    mockedApi.postDiscussion.mockResolvedValue({
      data: null,
      error: { status: 500, message: 'Post failed' },
    });

    render(<SessionDiscussionPanel nightTableId="table-1" />);
    await waitFor(() => {
      expect(screen.getByPlaceholderText('discussionPlaceholder')).toBeInTheDocument();
    });

    fireEvent.change(screen.getByPlaceholderText('discussionPlaceholder'), {
      target: { value: 'Hello' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'discussionSend' }));

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('Post failed');
    });
  });
});