import { jidNormalizedUser } from "@whiskeysockets/baileys";

export type GroupInfo = {
  jid: string;
  name: string;
  isCommunityAnnounce: boolean;
  linkedParent?: string;
  selfIsAdmin: boolean;
  participantCount: number;
};

function selfIdsMatch(
  participantId: string,
  selfJid: string,
  selfLid?: string | null,
): boolean {
  const normParticipant = jidNormalizedUser(participantId);
  const normSelf = jidNormalizedUser(selfJid);
  if (normParticipant === normSelf) return true;
  if (selfLid) {
    return (
      normParticipant === jidNormalizedUser(selfLid) ||
      participantId === selfLid
    );
  }
  return false;
}

export function classifyGroup(
  jid: string,
  subject: string | undefined,
  participants: Array<{ id: string; admin?: string | null }> | undefined,
  selfJid: string,
  announceFlag?: boolean,
  linkedParent?: string,
  selfLid?: string | null,
): GroupInfo {
  const self = participants?.find((p) => selfIdsMatch(p.id, selfJid, selfLid));
  const selfIsAdmin = Boolean(self?.admin);
  return {
    jid,
    name: subject || jid,
    isCommunityAnnounce: Boolean(announceFlag),
    linkedParent,
    selfIsAdmin,
    participantCount: participants?.length ?? 0,
  };
}