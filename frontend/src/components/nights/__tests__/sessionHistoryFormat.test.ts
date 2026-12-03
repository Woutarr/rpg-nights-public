import { formatSessionOccurrenceWindow } from '../sessionHistoryFormat';

describe('formatSessionOccurrenceWindow', () => {
  it('formats one date with a time range in the org timezone', () => {
    const line = formatSessionOccurrenceWindow(
      '2020-01-01T18:00:00Z',
      '2020-01-01T22:00:00Z',
      'Europe/Amsterdam',
      'en'
    );
    expect(line).toMatch(/·/);
    expect(line).toMatch(/–/);
    expect(line).not.toMatch(/18:00:00Z/);
    expect(line.split('·')[1]?.trim().match(/^\d/)).toBeTruthy();
  });

  it('uses start time only when end is missing', () => {
    const line = formatSessionOccurrenceWindow(
      '2020-01-01T18:00:00Z',
      undefined,
      'UTC',
      'en'
    );
    expect(line).not.toContain('–');
  });
});