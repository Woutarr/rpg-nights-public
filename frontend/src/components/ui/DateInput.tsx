'use client';

import { ChangeEvent, FocusEvent, InputHTMLAttributes, forwardRef, useEffect, useRef, useState } from 'react';

/** YYYY-MM-DD to dd/mm/yyyy; anything else becomes empty. */
function isoToDisplay(iso: string): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso);
  return m ? `${m[3]}/${m[2]}/${m[1]}` : '';
}

/** dd/mm/yyyy to YYYY-MM-DD, or null while incomplete or impossible. */
function displayToIso(text: string): string | null {
  const m = /^(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})$/.exec(text.trim());
  if (!m) return null;
  const [day, month, year] = [Number(m[1]), Number(m[2]), Number(m[3])];
  const d = new Date(Date.UTC(year, month - 1, day));
  if (d.getUTCMonth() !== month - 1 || d.getUTCDate() !== day) return null;
  return d.toISOString().slice(0, 10);
}

type DateInputProps = InputHTMLAttributes<HTMLInputElement>;

/**
 * Text field in dd/mm/yyyy with the browser's calendar behind a button.
 * `value` and `onChange` use YYYY-MM-DD, like a native date input.
 */
const DateInput = forwardRef<HTMLInputElement, DateInputProps>(
  ({ value, onChange, onBlur, name, min, max, disabled, className, ...props }, ref) => {
    const iso = typeof value === 'string' ? value : '';
    const [text, setText] = useState(() => isoToDisplay(iso));
    const picker = useRef<HTMLInputElement>(null);

    useEffect(() => {
      setText((current) => (displayToIso(current) === iso ? current : isoToDisplay(iso)));
    }, [iso]);

    const emit = (next: string) => {
      if (next === iso) return;
      onChange?.({ target: { value: next, name } } as ChangeEvent<HTMLInputElement>);
    };

    return (
      <>
        <input
          {...props}
          ref={ref}
          name={name}
          type="text"
          inputMode="numeric"
          placeholder="dd/mm/yyyy"
          disabled={disabled}
          className={`${className ?? ''} pr-11`}
          value={text}
          onChange={(e) => {
            setText(e.target.value);
            if (!e.target.value) emit('');
            const next = displayToIso(e.target.value);
            if (next) emit(next);
          }}
          onBlur={(e: FocusEvent<HTMLInputElement>) => {
            const next = displayToIso(text);
            setText(isoToDisplay(next ?? (text ? iso : '')));
            onBlur?.(e);
          }}
        />
        <button
          type="button"
          aria-label="Open calendar"
          disabled={disabled}
          className="absolute right-2 top-1/2 -translate-y-1/2 p-1 text-slate-400 hover:text-slate-700 dark:hover:text-white"
          onClick={() => picker.current?.showPicker?.()}
        >
          <span aria-hidden="true">📅</span>
        </button>
        <input
          ref={picker}
          type="date"
          aria-hidden="true"
          tabIndex={-1}
          className="pointer-events-none absolute bottom-0 right-0 h-0 w-0 opacity-0"
          min={min}
          max={max}
          value={iso}
          onChange={(e) => {
            setText(isoToDisplay(e.target.value));
            emit(e.target.value);
          }}
        />
      </>
    );
  }
);

DateInput.displayName = 'DateInput';

export { DateInput };
