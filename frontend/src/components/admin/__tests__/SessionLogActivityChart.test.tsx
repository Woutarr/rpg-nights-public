import { render, screen } from '@testing-library/react';
import { SessionLogActivityChart } from '@/components/admin/SessionLogActivityChart';

const labels = {
  chartTitle: 'Weekly activity',
  emptyChart: 'No activity',
  statSignups: 'Signups',
  statCancellations: 'Cancellations',
  statNoShows: 'No-shows',
};

describe('SessionLogActivityChart', () => {
  it('renders one column per period and legend series labels', () => {
    render(
      <SessionLogActivityChart
        buckets={[
          {
            periodStart: '2026-01-06',
            signups: 4,
            cancellations: 0,
            no_shows: 1,
          },
          {
            periodStart: '2026-01-13',
            signups: 0,
            cancellations: 2,
            no_shows: 0,
          },
        ]}
        grain="weekly"
        chartDateHint="All dates"
        labels={labels}
      />
    );

    expect(screen.getByText('No-shows')).toBeInTheDocument();
    expect(screen.getByLabelText(/Signups 4/)).toBeInTheDocument();
    expect(screen.getAllByTestId('activity-chart-column')).toHaveLength(2);
  });
});