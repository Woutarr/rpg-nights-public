'use client';

import { ChangeEvent, FocusEvent, InputHTMLAttributes, forwardRef, useEffect, useState } from 'react';

/** HH:mm from HH:mm or HH:mm:ss; anything else becomes empty. */
function toDisplay(value: string): string {
  return /^\d{2}:\d{2}/.exec(value)?.[0] ?? '';
}

/** Accepts 9:30, 09.30 or 0930; null while incomplete or impossible. */
function parseTime(text: string): string | null {
  const m = /^(\d{1,2})[:.](\d{2})$/.exec(text.trim()) ?? /^(\d{2})(\d{2})$/.exec(text.trim());
  if (!m || Number(m[1]) > 23 || Number(m[2]) > 59) return null;
  return `${m[1].padStart(2, '0')}:${m[2]}`;
}

type TimeInputProps = InputHTMLAttributes<HTMLInputElement>;

/**
 * 24-hour time field. A native time input follows the browser's language and
 * can show AM/PM. `value` and `onChange` use HH:mm.
 */
const TimeInput = forwardRef<HTMLInputElement, TimeInputProps>(
  ({ value, onChange, onBlur, name, ...props }, ref) => {
    const current = typeof value === 'string' ? toDisplay(value) : '';
    const [text, setText] = useState(current);

    useEffect(() => {
      setText((typed) => (parseTime(typed) === current ? typed : current));
    }, [current]);

    const emit = (next: string) => {
      if (next === current) return;
      onChange?.({ target: { value: next, name } } as ChangeEvent<HTMLInputElement>);
    };

    return (
      <input
        {...props}
        ref={ref}
        name={name}
        type="text"
        inputMode="numeric"
        placeholder="hh:mm"
        value={text}
        onChange={(e) => {
          setText(e.target.value);
          if (!e.target.value) emit('');
          const next = parseTime(e.target.value);
          if (next) emit(next);
        }}
        onBlur={(e: FocusEvent<HTMLInputElement>) => {
          setText(parseTime(text) ?? (text ? current : ''));
          onBlur?.(e);
        }}
      />
    );
  }
);

TimeInput.displayName = 'TimeInput';

export { TimeInput };
