'use client';

import { useEffect } from 'react';
import { scheduleScrollToFirstFieldError } from './scrollToFirstFieldError';

/** Scroll to the first invalid field when `signal` becomes truthy (e.g. after setting field errors). */
export function useScrollToFieldErrors(signal: unknown): void {
  useEffect(() => {
    if (signal == null) return;
    if (typeof signal === 'object' && Object.keys(signal as object).length === 0) return;
    if (signal === false || signal === '') return;
    scheduleScrollToFirstFieldError();
  }, [signal]);
}