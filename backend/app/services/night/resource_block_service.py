"""Venue / room / table blocks for a single night occurrence."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.night.entity import (
    NightBooking,
    NightOccurrence,
    NightResourceBlock,
    NightTable,
    Room,
    RoomTable,
    Venue,
)
from app.domain.night.schemas import NightResourceBlockCreate, NightResourceBlockRead
from app.domain.shared.entity import (
    NightBookingStatus,
    NightCancelCause,
    NightTableStatus,
)


class NightResourceBlockService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self._email_booking_ids: list[str] = []

    def consume_email_booking_ids(self) -> list[str]:
        ids = self._email_booking_ids[:]
        self._email_booking_ids.clear()
        return ids

    async def _path_for_room_table(self, room_table_id: UUID) -> tuple[UUID, UUID, UUID]:
        result = await self.db.execute(
            select(RoomTable.id, Room.id, Venue.id)
            .join(Room, RoomTable.room_id == Room.id)
            .join(Venue, Room.venue_id == Venue.id)
            .where(RoomTable.id == room_table_id)
        )
        row = result.one_or_none()
        if row is None:
            raise HTTPException(status_code=404, detail="Room table not found")
        return row[0], row[1], row[2]

    async def list_blocks(
        self, occurrence_id: UUID
    ) -> list[NightResourceBlockRead]:
        result = await self.db.execute(
            select(NightResourceBlock).where(
                NightResourceBlock.occurrence_id == occurrence_id
            )
        )
        return [
            NightResourceBlockRead(
                id=row.id,
                occurrence_id=row.occurrence_id,
                venue_id=row.venue_id,
                room_id=row.room_id,
                room_table_id=row.room_table_id,
            )
            for row in result.scalars().all()
        ]

    async def is_room_table_blocked(
        self, occurrence_id: UUID, room_table_id: UUID
    ) -> bool:
        _, room_id, venue_id = await self._path_for_room_table(room_table_id)
        result = await self.db.execute(
            select(NightResourceBlock).where(
                NightResourceBlock.occurrence_id == occurrence_id,
            )
        )
        for block in result.scalars().all():
            if block.room_table_id == room_table_id:
                return True
            if block.room_id == room_id:
                return True
            if block.venue_id == venue_id:
                return True
        return False

    async def blocked_resource_ids(
        self, occurrence_id: UUID
    ) -> tuple[set[UUID], set[UUID], set[UUID]]:
        """Expanded venue, room, and table ids closed for this occurrence."""
        venue_ids: set[UUID] = set()
        room_ids: set[UUID] = set()
        room_table_ids: set[UUID] = set()

        result = await self.db.execute(
            select(NightResourceBlock).where(
                NightResourceBlock.occurrence_id == occurrence_id
            )
        )
        for block in result.scalars().all():
            if block.venue_id is not None:
                venue_ids.add(block.venue_id)
                rooms = await self.db.execute(
                    select(Room.id).where(Room.venue_id == block.venue_id)
                )
                for room_id in rooms.scalars().all():
                    room_ids.add(room_id)
                tables = await self.db.execute(
                    select(RoomTable.id)
                    .join(Room, RoomTable.room_id == Room.id)
                    .where(Room.venue_id == block.venue_id)
                )
                for table_id in tables.scalars().all():
                    room_table_ids.add(table_id)
            elif block.room_id is not None:
                room_ids.add(block.room_id)
                tables = await self.db.execute(
                    select(RoomTable.id).where(RoomTable.room_id == block.room_id)
                )
                for table_id in tables.scalars().all():
                    room_table_ids.add(table_id)
            elif block.room_table_id is not None:
                room_table_ids.add(block.room_table_id)

        return venue_ids, room_ids, room_table_ids

    async def _cancel_tables_on_resource(
        self,
        occurrence_id: UUID,
        *,
        venue_id: Optional[UUID],
        room_id: Optional[UUID],
        room_table_id: Optional[UUID],
    ) -> int:
        now_utc = datetime.now(tz=timezone.utc)
        tables = await self.db.execute(
            select(NightTable).where(
                NightTable.occurrence_id == occurrence_id,
                NightTable.status.in_(
                    [NightTableStatus.DRAFT.value, NightTableStatus.PUBLISHED.value]
                ),
            )
        )
        cancelled = 0
        for table in tables.scalars().all():
            if table.room_table_id is None:
                continue
            _, t_room_id, t_venue_id = await self._path_for_room_table(
                table.room_table_id
            )
            matches = (
                room_table_id is not None and table.room_table_id == room_table_id
            ) or (room_id is not None and t_room_id == room_id) or (
                venue_id is not None and t_venue_id == venue_id
            )
            if not matches:
                continue
            await self._cancel_table_with_cause(
                table, NightCancelCause.RESOURCE_BLOCK.value, now_utc
            )
            cancelled += 1
        return cancelled

    async def _cancel_table_with_cause(
        self, table: NightTable, cause: str, now_utc: datetime
    ) -> None:
        table.status_before_cancel = table.status
        table.cancel_cause = cause
        table.status = NightTableStatus.CANCELLED.value
        table.cancelled_at = now_utc
        bookings = await self.db.execute(
            select(NightBooking).where(
                NightBooking.night_table_id == table.id,
                NightBooking.status != NightBookingStatus.CANCELLED.value,
            )
        )
        for booking in bookings.scalars().all():
            booking.status_before_cancel = booking.status
            booking.cancel_cause = cause
            booking.status = NightBookingStatus.CANCELLED.value
            self._email_booking_ids.append(str(booking.id))
        from app.services.night_table_image_service import NightTableImageService

        await NightTableImageService(self.db).purge_uploaded_cover(table)

    async def create_block(
        self,
        data: NightResourceBlockCreate,
        *,
        spot_closure_id: Optional[UUID] = None,
    ) -> tuple[NightResourceBlockRead, int]:
        flags = [data.venue_id, data.room_id, data.room_table_id]
        if sum(1 for f in flags if f is not None) != 1:
            raise HTTPException(
                status_code=400,
                detail="Exactly one of venue_id, room_id, or room_table_id is required",
            )
        occ = await self.db.get(NightOccurrence, data.occurrence_id)
        if occ is None:
            raise HTTPException(status_code=404, detail="Occurrence not found")

        row = NightResourceBlock(
            occurrence_id=data.occurrence_id,
            venue_id=data.venue_id,
            room_id=data.room_id,
            room_table_id=data.room_table_id,
            spot_closure_id=spot_closure_id,
        )
        self.db.add(row)
        try:
            await self.db.flush()
        except Exception as exc:
            raise HTTPException(
                status_code=409, detail="This resource is already blocked"
            ) from exc

        cancelled_count = await self._cancel_tables_on_resource(
            data.occurrence_id,
            venue_id=data.venue_id,
            room_id=data.room_id,
            room_table_id=data.room_table_id,
        )
        await self.db.commit()
        await self.db.refresh(row)
        return (
            NightResourceBlockRead(
                id=row.id,
                occurrence_id=row.occurrence_id,
                venue_id=row.venue_id,
                room_id=row.room_id,
                room_table_id=row.room_table_id,
            ),
            cancelled_count,
        )

    async def _table_matches_block(
        self,
        table: NightTable,
        *,
        venue_id: Optional[UUID],
        room_id: Optional[UUID],
        room_table_id: Optional[UUID],
    ) -> bool:
        if table.room_table_id is None:
            return False
        _, t_room_id, t_venue_id = await self._path_for_room_table(table.room_table_id)
        if room_table_id is not None and table.room_table_id == room_table_id:
            return True
        if room_id is not None and t_room_id == room_id:
            return True
        if venue_id is not None and t_venue_id == venue_id:
            return True
        return False

    async def _room_table_taken_by_other(
        self, occurrence_id: UUID, room_table_id: UUID, table_id: UUID
    ) -> bool:
        result = await self.db.execute(
            select(NightTable).where(
                NightTable.occurrence_id == occurrence_id,
                NightTable.room_table_id == room_table_id,
                NightTable.id != table_id,
                NightTable.status.in_(
                    [
                        NightTableStatus.DRAFT.value,
                        NightTableStatus.PUBLISHED.value,
                    ]
                ),
            )
        )
        return result.scalars().first() is not None

    async def delete_block(self, block_id: UUID) -> dict:
        row = await self.db.get(NightResourceBlock, block_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Block not found")
        occurrence_id = row.occurrence_id
        venue_id = row.venue_id
        room_id = row.room_id
        room_table_id = row.room_table_id

        restored_booking_ids: list[str] = []
        skipped_table_ids: list[str] = []
        tables_restored = 0

        tables = await self.db.execute(
            select(NightTable).where(
                NightTable.occurrence_id == occurrence_id,
                NightTable.cancel_cause == NightCancelCause.RESOURCE_BLOCK.value,
            )
        )
        for table in tables.scalars().all():
            if not await self._table_matches_block(
                table,
                venue_id=venue_id,
                room_id=room_id,
                room_table_id=room_table_id,
            ):
                continue
            if table.room_table_id and await self._room_table_taken_by_other(
                occurrence_id, table.room_table_id, table.id
            ):
                skipped_table_ids.append(str(table.id))
                continue
            if table.status_before_cancel:
                table.status = table.status_before_cancel
            else:
                table.status = NightTableStatus.DRAFT.value
            table.cancelled_at = None
            table.status_before_cancel = None
            table.cancel_cause = None
            tables_restored += 1

            bookings = await self.db.execute(
                select(NightBooking).where(
                    NightBooking.night_table_id == table.id,
                    NightBooking.cancel_cause == NightCancelCause.RESOURCE_BLOCK.value,
                )
            )
            for booking in bookings.scalars().all():
                if booking.status_before_cancel:
                    booking.status = booking.status_before_cancel
                else:
                    booking.status = NightBookingStatus.CANCELLED.value
                booking.status_before_cancel = None
                booking.cancel_cause = None
                if booking.status != NightBookingStatus.CANCELLED.value:
                    restored_booking_ids.append(str(booking.id))

        await self.db.delete(row)
        await self.db.commit()
        for bid in restored_booking_ids:
            self._email_booking_ids.append(bid)
        return {
            "tables_restored": tables_restored,
            "restored_booking_count": len(restored_booking_ids),
            "skipped_table_ids": skipped_table_ids,
        }