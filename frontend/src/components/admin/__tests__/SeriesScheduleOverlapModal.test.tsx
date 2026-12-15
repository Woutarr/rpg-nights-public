// Uses the real next-intl (jest.setup.js mocks it globally).
jest.unmock('next-intl');

import { fireEvent, render, screen } from '@testing-library/react';
import { NextIntlClientProvider } from 'next-intl';
import { SeriesScheduleOverlapModal } from '@/components/admin/SeriesScheduleOverlapModal';

const messages = {
  Nights: {
    seriesOverlapTitle: 'Overlapping series',
    seriesOverlapIntro: 'Intro text',
    seriesOverlapWith: 'Overlaps with {name}',
    seriesOverlapSharedSpots: 'Shared spots',
    seriesOverlapDates: 'Dates: {dates}',
    seriesOverlapChangeSchedule: 'Change schedule',
    seriesOverlapCloseOwn: 'Close on this series',
    seriesOverlapCloseOther: 'Close on {name}',
    seriesOverlapConfirmTitle: 'Confirm close',
    seriesOverlapConfirmCloseOwn: 'Close own',
    seriesOverlapConfirmCloseOther: 'Close other {name}',
    seriesOverlapSessionsCancelledWarning: 'Sessions will be cancelled',
    seriesOverlapNoSessionsListed: 'None',
    seriesOverlapConfirmButton: 'Confirm save',
  },
  Common: {
    cancel: 'Cancel',
    back: 'Back',
  },
};

const conflict = {
  other_series_id: 'other-1',
  other_series_name: 'Monthly RPG',
  shared_spots: [{ label: 'Hall / Basement / T1' }],
  colliding_dates: ['2026-06-03'],
  sessions_cancelled_if_close_own: [
    {
      night_table_id: 't1',
      title: 'Dragon Heist',
      occurrence_starts_at: '2026-06-03T17:00:00+00:00',
    },
  ],
  sessions_cancelled_if_close_other: [],
};

function renderModal(step: 'warn' | 'confirm' = 'warn') {
  const onChooseCloseOwn = jest.fn();
  render(
    <NextIntlClientProvider locale="en" messages={messages}>
      <SeriesScheduleOverlapModal
        isOpen
        conflicts={[conflict]}
        step={step}
        confirmAction={step === 'confirm' ? 'close_own' : null}
        otherSeriesName="Monthly RPG"
        sessionsToCancel={step === 'confirm' ? conflict.sessions_cancelled_if_close_own : []}
        onClose={jest.fn()}
        onChangeSchedule={jest.fn()}
        onChooseCloseOwn={onChooseCloseOwn}
        onChooseCloseOther={jest.fn()}
        onConfirm={jest.fn()}
        onBack={jest.fn()}
      />
    </NextIntlClientProvider>
  );
  return { onChooseCloseOwn };
}

describe('SeriesScheduleOverlapModal', () => {
  it('lists the other series and shared spots', () => {
    renderModal('warn');
    expect(screen.getByText('Overlaps with Monthly RPG')).toBeInTheDocument();
    expect(screen.getByText('Hall / Basement / T1')).toBeInTheDocument();
  });

  it('shows cancellation warning on confirm step', () => {
    renderModal('confirm');
    expect(screen.getByText('Sessions will be cancelled')).toBeInTheDocument();
    expect(screen.getByText('Dragon Heist')).toBeInTheDocument();
  });

  it('does not call close handlers until user chooses them', () => {
    const { onChooseCloseOwn } = renderModal('warn');
    expect(onChooseCloseOwn).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', { name: 'Close on this series' }));
    expect(onChooseCloseOwn).toHaveBeenCalledWith('other-1', 'Monthly RPG');
  });
});