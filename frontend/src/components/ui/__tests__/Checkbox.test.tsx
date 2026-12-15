import { fireEvent, render, screen } from '@testing-library/react';
import { Checkbox } from '../Checkbox';

describe('Checkbox', () => {
  it('links the label to the input when no id or name is given', () => {
    const onChange = jest.fn();
    render(<Checkbox label="Players pay" onChange={onChange} />);
    const input = screen.getByLabelText('Players pay');
    expect(input).toHaveAttribute('type', 'checkbox');
    fireEvent.click(screen.getByText('Players pay'));
    expect(onChange).toHaveBeenCalledTimes(1);
  });

  it('prefers an explicit id', () => {
    render(<Checkbox id="custom" label="Waitlist" />);
    expect(screen.getByLabelText('Waitlist')).toHaveAttribute('id', 'custom');
  });
});
