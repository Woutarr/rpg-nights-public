import { whatsAppGroupOptions } from '../whatsappGroups';

const group = (jid: string, name: string, participantCount: number) => ({
  jid,
  name,
  participantCount,
  isCommunityAnnounce: true,
  selfIsAdmin: true,
});

const describeDuplicate = (v: { name: string; count: number; id: string }) =>
  `${v.name}|${v.count}|${v.id}`;

describe('whatsAppGroupOptions', () => {
  it('adds member count and ID only to groups that share a name', () => {
    const options = whatsAppGroupOptions(
      [group('120006620@g.us', 'Club', 40), group('120004562@g.us', 'Club', 3), group('1@g.us', 'Other', 5)],
      describeDuplicate
    );

    expect(options).toEqual([
      { value: '120006620@g.us', label: 'Club|40|6620' },
      { value: '120004562@g.us', label: 'Club|3|4562' },
      { value: '1@g.us', label: 'Other' },
    ]);
  });
});
