import { render, screen, fireEvent } from '@testing-library/react';
import { SeriesLocationTree } from '../SeriesLocationTree';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
}));

const tree = [
  {
    id: 'v1',
    name: 'Hall',
    rooms: [
      {
        id: 'r1',
        venue_id: 'v1',
        name: 'Basement',
        tables: [
          { id: 't1', room_id: 'r1', label: 'T1' },
          { id: 't2', room_id: 'r1', label: 'T2' },
        ],
      },
    ],
  },
];

describe('SeriesLocationTree', () => {
  it('shows partial badge when only some tables in a room are selected', () => {
    const onChange = jest.fn();
    render(
      <SeriesLocationTree
        tree={tree}
        selectedTableIds={new Set(['t1'])}
        onChange={onChange}
      />
    );
    expect(screen.getByText('seriesLocationPartial')).toBeInTheDocument();
  });
});