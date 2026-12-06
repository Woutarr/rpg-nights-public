import { clampPlayersToVenueCap } from '../venuePlayerCap';
import type { NightTableFormValues } from '@/components/nights/NightTableFormFields';

const base: NightTableFormValues = {
  title: '',
  gameSystemName: '',
  language: 'nl',
  maxPlayers: 8,
  useMinPlayers: true,
  minPlayers: 6,
  useAgeLimit: false,
  minAge: '',
  useMaxAge: false,
  maxAge: '',
  description: '',
};

describe('clampPlayersToVenueCap', () => {
  it('lowers max and min players to the table cap', () => {
    const clamped = clampPlayersToVenueCap(base, 4);
    expect(clamped.maxPlayers).toBe(4);
    expect(clamped.minPlayers).toBe(4);
  });

  it('keeps counts when already within cap', () => {
    const clamped = clampPlayersToVenueCap({ ...base, maxPlayers: 3, minPlayers: 2 }, 4);
    expect(clamped.maxPlayers).toBe(3);
    expect(clamped.minPlayers).toBe(2);
  });
});