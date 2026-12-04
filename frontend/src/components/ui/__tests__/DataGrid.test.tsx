import { render, screen, fireEvent } from '@testing-library/react';
import { DataGrid } from '../DataGrid';

type Row = { id: string; name: string };

const columns = [
  {
    id: 'name',
    header: 'Name',
    sortable: true,
    sortKey: 'name',
    cell: (r: Row) => r.name,
  },
];

describe('DataGrid', () => {
  it('renders rows and paginates', () => {
    const onPageChange = jest.fn();
    render(
      <DataGrid
        rows={[{ id: '1', name: 'Alpha' }]}
        columns={columns}
        rowKey={(r) => r.id}
        total={10}
        skip={0}
        pageSize={5}
        onPageChange={onPageChange}
        previousLabel="Prev"
        nextLabel="Next"
      />
    );
    expect(screen.getAllByText('Alpha').length).toBeGreaterThan(0);
    fireEvent.click(screen.getByText('Next'));
    expect(onPageChange).toHaveBeenCalledWith(5);
  });

  it('marks selected row when selectedKey is set', () => {
    render(
      <DataGrid
        rows={[
          { id: '1', name: 'Alpha' },
          { id: '2', name: 'Beta' },
        ]}
        columns={columns}
        rowKey={(r) => r.id}
        total={2}
        skip={0}
        pageSize={25}
        onPageChange={jest.fn()}
        selectedKey="1"
        previousLabel="Prev"
        nextLabel="Next"
      />
    );
    const selected = screen
      .getAllByText('Alpha')
      .map((el) => el.closest('tr'))
      .find((row) => row !== null);
    expect(selected).toHaveAttribute('aria-selected', 'true');
  });

  it('renders mobile cards', () => {
    render(
      <DataGrid
        rows={[{ id: '1', name: 'Mobile row' }]}
        columns={columns}
        rowKey={(r) => r.id}
        total={1}
        skip={0}
        pageSize={25}
        onPageChange={jest.fn()}
        previousLabel="Prev"
        nextLabel="Next"
      />
    );
    expect(screen.getAllByText('Mobile row').length).toBeGreaterThan(0);
  });
});