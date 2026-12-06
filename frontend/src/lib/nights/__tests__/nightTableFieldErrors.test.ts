import { validateNightTableSession } from '../nightTableFieldErrors';
import type { NightTableFormValues } from '@/components/nights/NightTableFormFields';

const t = (key: string, values?: Record<string, number>) =>
  values?.max != null ? `${key}:${values.max}` : key;

const form: NightTableFormValues = {
  title: '',
  gameSystemName: '',
  language: 'nl',
  maxPlayers: 0,
  useMinPlayers: true,
  minPlayers: 10,
  useAgeLimit: false,
  minAge: '',
  useMaxAge: false,
  maxAge: '',
  description: '',
};

describe('validateNightTableSession', () => {
  it('collects all publish field errors at once', () => {
    const errors = validateNightTableSession(form, {
      mode: 'publish',
      occurrenceId: '',
      roomTableId: '',
      t,
    });
    expect(errors.title).toBe('titleRequired');
    expect(errors.occurrence).toBe('occurrenceRequired');
    expect(errors.roomTable).toBe('tableRequired');
    expect(errors.gameSystem).toBe('gameSystemRequired');
    expect(errors.maxPlayers).toBe('maxPlayersRequired');
    expect(errors.minPlayers).toBe('minPlayersExceedsMax');
  });

  it('rejects max players above the venue table cap when a table is selected', () => {
    const errors = validateNightTableSession(
      { ...form, title: 'Game', maxPlayers: 5, minPlayers: 2 },
      {
        mode: 'draft',
        occurrenceId: 'occ-1',
        roomTableId: 't1',
        roomTableMaxPlayers: 4,
        t,
      }
    );
    expect(errors.maxPlayers).toBe('maxPlayersExceedsVenue:4');
  });
});