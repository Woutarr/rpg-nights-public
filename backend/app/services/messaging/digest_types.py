"""Data transfer objects for organisation message digests."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import List, Optional
from uuid import UUID

from app.domain.messaging.enums import MessageType


@dataclass
class DigestTableRow:
    table_id: UUID
    title: str
    confirmed_count: int
    max_players: int
    venue_id: UUID
    venue_name: str
    room_name: str
    table_label: str
    night_date: Optional[date] = None
    starts_at_local: Optional[str] = None
    is_full: bool = False


@dataclass
class DigestVenueGroup:
    venue_id: UUID
    venue_name: str
    tables: List[DigestTableRow] = field(default_factory=list)


@dataclass
class DigestDateGroup:
    night_date: date
    starts_at_local: Optional[str] = None
    venue_groups: List[DigestVenueGroup] = field(default_factory=list)


@dataclass
class CancellationLine:
    kind: str
    local_date: date
    title: Optional[str] = None
    occurrence_id: Optional[UUID] = None
    table_id: Optional[UUID] = None


@dataclass
class OrgMessageDigest:
    organization_id: UUID
    org_slug: str
    message_type: MessageType = MessageType.OPEN_SEAT_DIGEST
    target_date: Optional[date] = None
    venue_groups: List[DigestVenueGroup] = field(default_factory=list)
    date_groups: List[DigestDateGroup] = field(default_factory=list)
    cancellations: List[CancellationLine] = field(default_factory=list)
    window_start: datetime = field(default_factory=lambda: datetime.now())
    window_end: datetime = field(default_factory=lambda: datetime.now())

    @property
    def table_count(self) -> int:
        if self.date_groups:
            return sum(
                len(g.tables)
                for dg in self.date_groups
                for g in dg.venue_groups
            )
        return sum(len(group.tables) for group in self.venue_groups)

    @property
    def is_empty(self) -> bool:
        if self.message_type == MessageType.CANCELLATIONS:
            return not self.cancellations
        if self.date_groups:
            return self.table_count == 0
        return self.table_count == 0


# Backward-compatible alias used by existing open-seat tests and builders.
OpenSeatDigest = OrgMessageDigest