import { scrollToFirstFieldError } from '../scrollToFirstFieldError';

describe('scrollToFirstFieldError', () => {
  it('scrolls to the first element with aria-invalid in document order', () => {
    document.body.innerHTML = `
      <input id="second" aria-invalid="true" />
      <input id="first" aria-invalid="true" />
    `;
    const topmost = document.getElementById('second') as HTMLInputElement;
    const scrollIntoView = jest.fn();
    topmost.scrollIntoView = scrollIntoView;
    topmost.focus = jest.fn();

    scrollToFirstFieldError();

    expect(scrollIntoView).toHaveBeenCalledWith({ behavior: 'smooth', block: 'center' });
    expect(topmost.focus).toHaveBeenCalledWith({ preventScroll: true });
  });
});