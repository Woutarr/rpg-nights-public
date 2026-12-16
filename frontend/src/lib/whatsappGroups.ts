import { WhatsAppGroupCandidate } from '@/lib/api/endpoints/messaging';

export interface DuplicateGroupParts extends Record<string, string | number> {
  name: string;
  count: number;
  id: string;
}

/** Select options; groups sharing a name also show their size and the end of their ID. */
export function whatsAppGroupOptions(
  groups: WhatsAppGroupCandidate[],
  describeDuplicate: (parts: DuplicateGroupParts) => string
) {
  return groups.map((group) => {
    const name = group.name || group.jid;
    const isDuplicate = groups.filter((g) => g.name === group.name).length > 1;
    return {
      value: group.jid,
      label: isDuplicate
        ? describeDuplicate({
            name,
            count: group.participantCount ?? 0,
            id: group.jid.split('@')[0].slice(-4),
          })
        : name,
    };
  });
}
