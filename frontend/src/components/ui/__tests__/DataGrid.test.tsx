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
    expect(screen.getByText('Alpha')).toBeInTheDocument();
    fireEvent.click(screen.getByText('Next'));
    expect(onPageChange).toHaveBeenCalledWith(5);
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