import { mergeSeriesAgeBoundsIntoForm } from '../seriesAgeForm';
import type { NightTableFormValues } from '@/components/nights/NightTableFormFields';

const emptyForm: NightTableFormValues = {
  title: '',
  gameSystemName: '',
  language: 'nl',
  maxPlayers: 5,
  useMinPlayers: false,
  minPlayers: '',
  useAgeLimit: false,
  minAge: '',
  useMaxAge: false,
  maxAge: '',
  description: '',
};

describe('mergeSeriesAgeBoundsIntoForm', () => {
  it('prefills series floor and keeps stricter session min', () => {
    const merged = mergeSeriesAgeBoundsIntoForm(
      { ...emptyForm, useAgeLimit: true, minAge: 18 },
      { seriesMinAge: 16 }
    );
    expect(merged.useAgeLimit).toBe(true);
    expect(merged.minAge).toBe(18);
  });

  it('raises min to series floor when session was looser', () => {
    const merged = mergeSeriesAgeBoundsIntoForm(
      { ...emptyForm, useAgeLimit: true, minAge: 12 },
      { seriesMinAge: 16 }
    );
    expect(merged.minAge).toBe(16);
  });

  it('prefills series min and max on an empty form', () => {
    const merged = mergeSeriesAgeBoundsIntoForm(emptyForm, {
      seriesMinAge: 16,
      seriesMaxAge: 18,
    });
    expect(merged.useAgeLimit).toBe(true);
    expect(merged.useMaxAge).toBe(true);
    expect(merged.minAge).toBe(16);
    expect(merged.maxAge).toBe(18);
  });
});