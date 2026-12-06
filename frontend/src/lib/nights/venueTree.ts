import type { VenueTreeNode } from '@/components/admin/OccurrenceResourceTree';
import { nightsApi } from '@/lib/api';

export async function fetchOrgVenueTree(organizationId: string): Promise<VenueTreeNode[]> {
  const v = await nightsApi.listVenues(organizationId);
  if (!v.data?.length) return [];
  return Promise.all(
    v.data.map(async (venue) => {
      const roomsRes = await nightsApi.listRooms(venue.id);
      const rooms = await Promise.all(
        (roomsRes.data ?? []).map(async (room) => {
          const tablesRes = await nightsApi.listRoomTables(room.id);
          return {
            id: room.id,
            venue_id: venue.id,
            name: room.name,
            tables: (tablesRes.data ?? []).map((table) => ({
              id: table.id,
              room_id: room.id,
              label: table.label,
            })),
          };
        })
      );
      return { id: venue.id, name: venue.name, rooms };
    })
  );
}