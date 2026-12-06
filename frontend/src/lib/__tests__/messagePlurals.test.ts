import { createTranslator } from 'next-intl';
import en from '../../../messages/en.json';
import nl from '../../../messages/nl.json';

describe('message catalog count plurals', () => {
  const tEnNightTable = createTranslator({
    locale: 'en',
    namespace: 'NightTable',
    messages: en.NightTable,
  });
  const tNlNightTable = createTranslator({
    locale: 'nl',
    namespace: 'NightTable',
    messages: nl.NightTable,
  });
  const tEnNights = createTranslator({
    locale: 'en',
    namespace: 'Nights',
    messages: en.Nights,
  });
  const tNlNights = createTranslator({
    locale: 'nl',
    namespace: 'Nights',
    messages: nl.Nights,
  });
  const tEnCredits = createTranslator({
    locale: 'en',
    namespace: 'MyCredits',
    messages: en.MyCredits,
  });

  it('formats seatsAvailable for one and many (en)', () => {
    expect(tEnNightTable('seatsAvailable', { count: 1 })).toBe('1 seat left');
    expect(tEnNightTable('seatsAvailable', { count: 2 })).toBe('2 seats left');
  });

  it('formats seatsAvailable for one and many (nl)', () => {
    expect(tNlNightTable('seatsAvailable', { count: 1 })).toBe('1 plaats vrij');
    expect(tNlNightTable('seatsAvailable', { count: 2 })).toBe('2 plaatsen vrij');
  });

  it('formats seat capacity lines from max (en)', () => {
    expect(tEnNights('seats', { confirmed: 0, max: 1 })).toBe('0/1 seat');
    expect(tEnNights('seats', { confirmed: 1, max: 4 })).toBe('1/4 seats');
    expect(tEnNights('tableSeats', { count: 1 })).toBe('1 seat');
    expect(tEnNights('tablesFreeOf', { open: 1, total: 1 })).toBe('1 of 1 table free');
    expect(tEnNights('tablesFreeOf', { open: 1, total: 3 })).toBe('1 of 3 tables free');
  });

  it('formats seat capacity lines from max (nl)', () => {
    expect(tNlNights('seats', { confirmed: 0, max: 1 })).toBe('0/1 plaats');
    expect(tNlNights('tableSeats', { count: 1 })).toBe('1 speler');
  });

  it('formats earnedGeneric credits', () => {
    expect(tEnCredits('earnedGeneric', { amount: 1 })).toBe('+1 credit');
    expect(tEnCredits('earnedGeneric', { amount: 5 })).toBe('+5 credits');
  });
});