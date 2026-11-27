import { render, screen, fireEvent } from '@testing-library/react';
import { MultiSelect } from '../MultiSelect';

describe('MultiSelect', () => {
  const options = [
    { value: 'a', label: 'Alpha' },
    { value: 'b', label: 'Beta' },
  ];

  it('toggles selection via checkbox', () => {
    const onChange = jest.fn();
    render(
      <MultiSelect
        options={options}
        value={[]}
        onChange={onChange}
        label="Orgs"
      />
    );
    const trigger = screen.getByRole('button');
    fireEvent.click(trigger);
    const boxes = screen.getAllByRole('checkbox');
    fireEvent.click(boxes[0]);
    expect(onChange).toHaveBeenCalledWith(['a']);
  });

  it('shows selected labels as chips', () => {
    render(
      <MultiSelect
        options={options}
        value={['a']}
        onChange={() => {}}
      />
    );
    expect(screen.getByText('Alpha')).toBeInTheDocument();
  });
});
