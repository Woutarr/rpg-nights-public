export type GroupInfo = {
  jid: string;
  name: string;
  isCommunityAnnounce: boolean;
  linkedParent?: string;
  selfIsAdmin: boolean;
};

export function classifyGroup(
  jid: string,
  subject: string | undefined,
  participants: Array<{ id: string; admin?: string | null }> | undefined,
  selfJid: string,
  announceFlag?: boolean,
  linkedParent?: string,
): GroupInfo {
  const self = participants?.find((p) => p.id === selfJid);
  const selfIsAdmin = Boolean(self?.admin);
  return {
    jid,
    name: subject || jid,
    isCommunityAnnounce: Boolean(announceFlag),
    linkedParent,
    selfIsAdmin,
  };
}