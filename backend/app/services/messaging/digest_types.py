"""Data transfer objects for open-seat digest building."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import List, Optional
from uuid import UUID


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


@dataclass
class DigestVenueGroup:
    venue_id: UUID
    venue_name: str
    tables: List[DigestTableRow] = field(default_factory=list)


@dataclass
class OpenSeatDigest:
    organization_id: UUID
    org_slug: str
    target_date: Optional[date] = None
    venue_groups: List[DigestVenueGroup] = field(default_factory=list)
    window_start: datetime = field(default_factory=lambda: datetime.now())
    window_end: datetime = field(default_factory=lambda: datetime.now())

    @property
    def table_count(self) -> int:
        return sum(len(group.tables) for group in self.venue_groups)

    @property
    def is_empty(self) -> bool:
        return self.table_count == 0