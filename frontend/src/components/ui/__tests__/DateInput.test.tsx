import { useState } from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { Input } from '../Input';
import { formatDate, formatTime } from '@/lib/utils';

function Harness({ initial = '', onValue }: { initial?: string; onValue: (v: string) => void }) {
  const [value, setValue] = useState(initial);
  return (
    <Input
      id="d"
      label="Start"
      type="date"
      value={value}
      onChange={(e) => {
        setValue(e.target.value);
        onValue(e.target.value);
      }}
    />
  );
}

describe('date input', () => {
  it('shows the ISO value as dd/mm/yyyy', () => {
    render(<Harness initial="2026-12-06" onValue={jest.fn()} />);
    expect(screen.getByLabelText('Start')).toHaveValue('06/12/2026');
  });

  it('reports typed dd/mm/yyyy as ISO', () => {
    const onValue = jest.fn();
    render(<Harness onValue={onValue} />);
    fireEvent.change(screen.getByLabelText('Start'), { target: { value: '3/2/2027' } });
    expect(onValue).toHaveBeenLastCalledWith('2027-02-03');
  });

  it('rejects impossible dates and restores the last value', () => {
    const onValue = jest.fn();
    render(<Harness initial="2026-12-06" onValue={onValue} />);
    const input = screen.getByLabelText('Start');
    fireEvent.change(input, { target: { value: '31/02/2027' } });
    fireEvent.blur(input);
    expect(onValue).not.toHaveBeenCalled();
    expect(input).toHaveValue('06/12/2026');
  });

  it('clears the value when emptied', () => {
    const onValue = jest.fn();
    render(<Harness initial="2026-12-06" onValue={onValue} />);
    fireEvent.change(screen.getByLabelText('Start'), { target: { value: '' } });
    expect(onValue).toHaveBeenLastCalledWith('');
  });
});

describe('date and time display', () => {
  it('uses dd/mm/yyyy and a 24-hour clock', () => {
    expect(formatDate('2026-12-06T19:30:00Z', 'Europe/Amsterdam')).toBe('06/12/2026');
    expect(formatTime('2026-12-06T19:30:00Z', 'Europe/Amsterdam')).toBe('20:30');
  });
});
