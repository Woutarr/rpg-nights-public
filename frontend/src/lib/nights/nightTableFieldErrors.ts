import type { ApiError } from '@/lib/api/types';
import type { NightTableFormValues } from '@/components/nights/NightTableFormFields';

export type NightTableSessionFieldErrors = Partial<{
  title: string;
  gameSystem: string;
  language: string;
  maxPlayers: string;
  minPlayers: string;
  minAge: string;
  maxAge: string;
  occurrence: string;
  roomTable: string;
  draftRoster: string;
}>;

type ValidateMode = 'draft' | 'publish' | 'editSave' | 'editPublish';

export function hasFieldErrors(errors: NightTableSessionFieldErrors): boolean {
  return Object.keys(errors).length > 0;
}

function assertVenuePlayerCap(
  form: NightTableFormValues,
  roomTableMaxPlayers: number | null | undefined,
  errors: NightTableSessionFieldErrors,
  t: (key: string, values?: Record<string, number>) => string
): void {
  if (roomTableMaxPlayers == null) return;
  if (form.maxPlayers > roomTableMaxPlayers) {
    errors.maxPlayers = t('maxPlayersExceedsVenue', { max: roomTableMaxPlayers });
  }
}

export function validateNightTableSession(
  form: NightTableFormValues,
  opts: {
    mode: ValidateMode;
    occurrenceId: string;
    roomTableId: string;
    roomTableMaxPlayers?: number | null;
    t: (key: string, values?: Record<string, number>) => string;
  }
): NightTableSessionFieldErrors {
  const errors: NightTableSessionFieldErrors = {};

  if (!form.title.trim()) {
    errors.title = opts.t('titleRequired');
  }

  if (opts.mode === 'draft' && !opts.occurrenceId) {
    errors.occurrence = opts.t('occurrenceRequired');
  }

  if (
    opts.roomTableId &&
    form.maxPlayers >= 1
  ) {
    assertVenuePlayerCap(form, opts.roomTableMaxPlayers, errors, opts.t);
  }

  if (opts.mode === 'publish' || opts.mode === 'editPublish') {
    if (!opts.occurrenceId) {
      errors.occurrence = opts.t('occurrenceRequired');
    }
    if (!opts.roomTableId) {
      errors.roomTable = opts.t('tableRequired');
    }
    if (!form.gameSystemName.trim()) {
      errors.gameSystem = opts.t('gameSystemRequired');
    }
    if (!form.maxPlayers || form.maxPlayers < 1) {
      errors.maxPlayers = opts.t('maxPlayersRequired');
    }
    if (
      form.useMinPlayers &&
      form.minPlayers !== '' &&
      form.minPlayers > form.maxPlayers
    ) {
      errors.minPlayers = opts.t('minPlayersExceedsMax');
    }
  }

  if (opts.mode === 'editSave' || opts.mode === 'editPublish') {
    if (
      form.useMinPlayers &&
      form.minPlayers !== '' &&
      form.minPlayers > form.maxPlayers
    ) {
      errors.minPlayers = opts.t('minPlayersExceedsMax');
    }
  }

  return errors;
}

type PydanticIssue = {
  msg?: string;
  loc?: (string | number)[];
  type?: string;
};

function assignBackendField(
  field: string | undefined,
  message: string,
  target: NightTableSessionFieldErrors
): boolean {
  switch (field) {
    case 'max_players':
      target.maxPlayers = message;
      return true;
    case 'min_players':
      target.minPlayers = message;
      return true;
    case 'title':
      target.title = message;
      return true;
    case 'game_system_name':
      target.gameSystem = message;
      return true;
    case 'language':
      target.language = message;
      return true;
    case 'min_age':
      target.minAge = message;
      return true;
    case 'max_age':
      target.maxAge = message;
      return true;
    case 'occurrence_id':
      target.occurrence = message;
      return true;
    case 'room_table_id':
      target.roomTable = message;
      return true;
    default:
      return false;
  }
}

export function mapNightTableApiError(
  error: ApiError,
  message: string
): { fieldErrors: NightTableSessionFieldErrors; formError?: string } {
  const fieldErrors: NightTableSessionFieldErrors = {};
  const lower = message.toLowerCase();

  if (Array.isArray(error.detail)) {
    for (const issue of error.detail as PydanticIssue[]) {
      const loc = issue.loc ?? [];
      const field = typeof loc[loc.length - 1] === 'string' ? String(loc[loc.length - 1]) : undefined;
      const text = issue.msg ?? message;
      assignBackendField(field, text, fieldErrors);
    }
    if (hasFieldErrors(fieldErrors)) {
      return { fieldErrors };
    }
  }

  if (lower.includes('max_players cannot exceed venue') || lower.includes('venue table limit')) {
    fieldErrors.maxPlayers = message;
    return { fieldErrors };
  }
  if (lower.includes('min_players cannot exceed max_players')) {
    fieldErrors.minPlayers = message;
    return { fieldErrors };
  }
  if (lower.includes('max players cannot be below current confirmed')) {
    fieldErrors.maxPlayers = message;
    return { fieldErrors };
  }
  if (lower.includes('min_age cannot exceed max_age')) {
    fieldErrors.minAge = message;
    return { fieldErrors };
  }
  if (lower.includes('language must be')) {
    fieldErrors.language = message;
    return { fieldErrors };
  }
  if (lower.includes('session min_age') || lower.includes('minimum age')) {
    fieldErrors.minAge = message;
    return { fieldErrors };
  }
  if (lower.includes('session max_age') || lower.includes('maximum age')) {
    fieldErrors.maxAge = message;
    return { fieldErrors };
  }
  if (lower.includes('occurrence must be in the future')) {
    fieldErrors.occurrence = message;
    return { fieldErrors };
  }
  if (lower.includes('table is already taken')) {
    fieldErrors.roomTable = message;
    return { fieldErrors };
  }
  if (lower.includes('publishing requires occurrence and table') || lower.includes('complete before publishing')) {
    if (!lower.includes('game system')) {
      // partial — map what's mentioned
    }
    if (lower.includes('occurrence')) fieldErrors.occurrence = message;
    if (lower.includes('table')) fieldErrors.roomTable = message;
    if (lower.includes('game system')) fieldErrors.gameSystem = message;
    if (lower.includes('max players')) fieldErrors.maxPlayers = message;
    if (hasFieldErrors(fieldErrors)) return { fieldErrors };
  }
  if (
    message === 'draft_roster_exceeds_max_players' ||
    message === 'draft_roster_overlap' ||
    message === 'draft_roster_age'
  ) {
    fieldErrors.draftRoster = message;
    return { fieldErrors };
  }

  return { fieldErrors, formError: message };
}
