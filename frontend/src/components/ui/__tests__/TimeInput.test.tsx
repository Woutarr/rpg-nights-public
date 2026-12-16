import { useState } from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { Input } from '../Input';

function Harness({ initial = '', onValue }: { initial?: string; onValue: (v: string) => void }) {
  const [value, setValue] = useState(initial);
  return (
    <Input
      id="t"
      label="Start"
      type="time"
      value={value}
      onChange={(e) => {
        setValue(e.target.value);
        onValue(e.target.value);
      }}
    />
  );
}

describe('time input', () => {
  it('shows a 24-hour value, not AM/PM', () => {
    render(<Harness initial="19:00:00" onValue={jest.fn()} />);
    const input = screen.getByLabelText('Start');
    expect(input).toHaveAttribute('type', 'text');
    expect(input).toHaveValue('19:00');
  });

  it.each([
    ['21:30', '21:30'],
    ['9.05', '09:05'],
    ['2315', '23:15'],
  ])('reads %s as %s', (typed, expected) => {
    const onValue = jest.fn();
    render(<Harness onValue={onValue} />);
    fireEvent.change(screen.getByLabelText('Start'), { target: { value: typed } });
    expect(onValue).toHaveBeenLastCalledWith(expected);
  });

  it('rejects impossible times and restores the last value', () => {
    const onValue = jest.fn();
    render(<Harness initial="19:00" onValue={onValue} />);
    const input = screen.getByLabelText('Start');
    fireEvent.change(input, { target: { value: '25:00' } });
    fireEvent.blur(input);
    expect(onValue).not.toHaveBeenCalled();
    expect(input).toHaveValue('19:00');
  });
});
