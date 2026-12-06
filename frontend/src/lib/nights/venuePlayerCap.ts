import type { NightTableFormValues } from '@/components/nights/NightTableFormFields';

/** Clamp session player counts to the physical table cap (at least 1). */
export function clampPlayersToVenueCap(
  form: NightTableFormValues,
  tableMax: number
): NightTableFormValues {
  const cap = Math.max(1, tableMax);
  const maxPlayers = Math.min(Math.max(1, form.maxPlayers), cap);
  let minPlayers = form.minPlayers;
  if (form.useMinPlayers && minPlayers !== '' && minPlayers > maxPlayers) {
    minPlayers = maxPlayers;
  }
  return { ...form, maxPlayers, minPlayers };
}