import { render, screen } from '@testing-library/react';
import { DraftTableHoldDialog } from '../DraftTableHoldDialog';

jest.mock('next-intl', () => ({
  useLocale: () => 'en',
  useTranslations: () => (key: string, values?: Record<string, string>) => {
    if (key === 'draftTableHoldMessage') {
      return `Hold until ${values?.date} at ${values?.time}`;
    }
    const labels: Record<string, string> = {
      draftTableHoldTitle: 'Table reservation',
      draftTableHoldBack: 'Back',
    };
    return labels[key] ?? key;
  },
}));

jest.mock('@/lib/utils', () => ({
  ...jest.requireActual('@/lib/utils'),
  formatDate: () => 'March 3, 2026',
  formatTime: () => '14:00',
}));

describe('DraftTableHoldDialog', () => {
  it('shows formatted hold end in the message', () => {
    render(
      <DraftTableHoldDialog
        isOpen
        holdEndsAt={new Date('2026-03-03T13:00:00.000Z')}
        confirmLabel="Save draft"
        onClose={jest.fn()}
        onConfirm={jest.fn()}
      />
    );

    expect(screen.getByText('Table reservation')).toBeInTheDocument();
    expect(
      screen.getByText('Hold until March 3, 2026 at 14:00')
    ).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Save draft' })).toBeInTheDocument();
  });
});