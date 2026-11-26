import { render, screen } from '@testing-library/react';
import { OpenSeatDigestPanel } from '../OpenSeatDigestPanel';
import { messagingApi } from '@/lib/api/endpoints/messaging';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string, values?: Record<string, number>) => {
    if (key === 'partLabel' && values) {
      return `Part ${values.index}/${values.total}`;
    }
    const labels: Record<string, string> = {
      digestTitle: 'Digest',
      refresh: 'Refresh',
      loading: 'Loading',
      emptyDigest: 'No tables',
      copyPart: 'Copy',
      copied: 'Copied',
    };
    return labels[key] ?? key;
  },
}));

jest.mock('@/lib/api/endpoints/messaging', () => ({
  messagingApi: {
    getDigestPreview: jest.fn(),
  },
}));

describe('OpenSeatDigestPanel', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('shows empty state without copy buttons', async () => {
    (messagingApi.getDigestPreview as jest.Mock).mockResolvedValue({
      data: { parts: [], table_count: 0, empty: true },
    });
    render(<OpenSeatDigestPanel organizationId="org-1" />);
    expect(await screen.findByText('No tables')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Copy' })).not.toBeInTheDocument();
  });

  it('hides copy buttons when allowCopy is false', async () => {
    (messagingApi.getDigestPreview as jest.Mock).mockResolvedValue({
      data: {
        parts: ['line one'],
        table_count: 1,
        empty: false,
      },
    });
    render(<OpenSeatDigestPanel organizationId="org-1" allowCopy={false} />);
    expect(await screen.findByText('line one')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Copy' })).not.toBeInTheDocument();
  });

  it('shows copy button per part', async () => {
    (messagingApi.getDigestPreview as jest.Mock).mockResolvedValue({
      data: {
        parts: ['line one', 'line two'],
        table_count: 2,
        empty: false,
      },
    });
    render(<OpenSeatDigestPanel organizationId="org-1" />);
    expect(await screen.findAllByRole('button', { name: 'Copy' })).toHaveLength(2);
  });
});