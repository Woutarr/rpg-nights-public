/**
 * Scroll to the first form control marked invalid (aria-invalid="true").
 */
export function scrollToFirstFieldError(root?: ParentNode): void {
  if (typeof document === 'undefined') return;
  const scope = root ?? document;
  const el = scope.querySelector('[aria-invalid="true"]');
  if (!(el instanceof HTMLElement)) return;
  el.scrollIntoView({ behavior: 'smooth', block: 'center' });
  if (
    el instanceof HTMLInputElement ||
    el instanceof HTMLSelectElement ||
    el instanceof HTMLTextAreaElement
  ) {
    el.focus({ preventScroll: true });
  }
}

/** Run scroll after React has painted field error state. */
export function scheduleScrollToFirstFieldError(root?: ParentNode): void {
  if (typeof window === 'undefined') return;
  requestAnimationFrame(() => {
    requestAnimationFrame(() => scrollToFirstFieldError(root));
  });
}

export function onRhfInvalid(): void {
  scheduleScrollToFirstFieldError();
}