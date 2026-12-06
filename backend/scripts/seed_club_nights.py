"""Club night fixture data shared by seed_db."""
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from typing import Optional
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from app.domain.gm_credit.entity import (
    GmCreditLedgerEntry,
    GmCreditLedgerEntryType,
    GmCreditRedemption,
    GmCreditRedemptionStatus,
    GmCreditStore,
)
from app.domain.media.entity import AuditLog
from app.domain.night.entity import (
    GameSystem,
    NightBooking,
    NightOccurrence,
    NightResourceBlock,
    NightSeries,
    NightTable,
    Room,
    RoomTable,
    Venue,
)
from app.domain.models import User
from app.domain.organization.entity import Organization
from app.domain.shared.entity import (
    NightBookingStatus,
    NightOccurrenceStatus,
    NightSeriesFrequency,
    NightTableStatus,
)
from app.services.night.game_system_normalize import normalize_game_system_name
from app.services.night.recurrence import occurrence_bounds_for_date
from sqlalchemy import func, select

_RPG_SYSTEMS_FILE = Path(__file__).resolve().parents[1] / "fixtures" / "rpg_systems.txt"
_SEED_IMAGE_URLS: dict[str, str] = {
    "dungeons and dragons 5e": "/game-systems/dungeons-and-dragons-5e.png",
    "pathfinder 2e": "/game-systems/pathfinder-2e.png",
    "call of cthulhu": "/game-systems/call-of-cthulhu.png",
    "blades in the dark": "/game-systems/blades-in-the-dark.png",
}

_IMAGE_KEYS = tuple(_SEED_IMAGE_URLS.keys())

_PAST_SESSION_TITLES = (
    "Finished Delve",
    "Settled Heist",
    "Museum of Shadows",
    "Docks Score",
    "Forgotten Tombs",
    "Winter One-Shot",
    "Curtain Call",
)

_PAST_SESSION_STATUSES = (
    NightTableStatus.SESSION_COMPLETED.value,
    NightTableStatus.COMPLETED.value,
    NightTableStatus.ARCHIVED.value,
)

MAX_TABLES_PER_ROOM = 3


@dataclass(frozen=True)
class RoomSpec:
    name: str
    table_count: int


@dataclass(frozen=True)
class VenueSpec:
    name: str
    address: str
    rooms: tuple[RoomSpec, ...]


LEIDEN_VENUE_SPECS: tuple[VenueSpec, ...] = (
    VenueSpec(
        name="Grotius Centre",
        address="Steenschuur 25, 2311 ES Leiden",
        rooms=(
            RoomSpec("Main hall", 3),
            RoomSpec("Kleine zaal", 3),
        ),
    ),
    VenueSpec(
        name="Scheltema",
        address="Marktsteeg 1, 2311 CS Leiden",
        rooms=(
            RoomSpec("Leeszaal", 3),
            RoomSpec("Achterzaal", 3),
        ),
    ),
)

HAGUE_VENUE_SPECS: tuple[VenueSpec, ...] = (
    VenueSpec(
        name="Het Nutshuis",
        address="Riviervismarkt 5, 2513 AM Den Haag",
        rooms=(
            RoomSpec("Zaal boven", 3),
            RoomSpec("Zaal beneden", 3),
        ),
    ),
    VenueSpec(
        name="Bibliotheek Den Haag",
        address="Spui 68, 2511 BT Den Haag",
        rooms=(
            RoomSpec("Studio", 3),
            RoomSpec("Vergaderzaal", 3),
        ),
    ),
)

PRIVATE_VENUE_SPECS: tuple[VenueSpec, ...] = (
    VenueSpec(
        name="De Besloten Kelder",
        address="Oudegracht 12, 3511 AE Utrecht",
        rooms=(
            RoomSpec("Kelderzaal", 3),
            RoomSpec("Tapzaal", 3),
        ),
    ),
    VenueSpec(
        name="Cultuurcentrum Utrecht",
        address="Lange Viestraat 2, 3511 BK Utrecht",
        rooms=(
            RoomSpec("Studio", 3),
            RoomSpec("Workshop", 3),
        ),
    ),
)


@dataclass
class TableFixture:
    title: str
    description: str
    gm_user_id: UUID
    game_system_id: UUID
    max_players: int
    min_players: int = 2
    language: str = "en"
    min_age: int | None = None
    confirmed_user_ids: list[UUID] = field(default_factory=list)
    cancelled_today_user_ids: list[UUID] = field(default_factory=list)
    waiting_user_ids: list[UUID] = field(default_factory=list)
    paid_user_ids: list[UUID] = field(default_factory=list)
    status: str = NightTableStatus.PUBLISHED.value
    cancelled_at: datetime | None = None
    occurrence_weeks_offset: int = 0
    close_credit_awarded: bool = False


def validate_venue_specs(venues: tuple[VenueSpec, ...]) -> None:
    if len(venues) < 2:
        raise ValueError("seed layout requires at least two venues")
    for venue in venues:
        if len(venue.rooms) < 2:
            raise ValueError(f"{venue.name} needs at least two rooms")
        for room in venue.rooms:
            if room.table_count < 1 or room.table_count > MAX_TABLES_PER_ROOM:
                raise ValueError(
                    f"{venue.name} / {room.name}: table_count must be 1–"
                    f"{MAX_TABLES_PER_ROOM}"
                )


def slots_per_venue(venues: tuple[VenueSpec, ...]) -> list[int]:
    return [sum(room.table_count for room in venue.rooms) for venue in venues]


def total_physical_table_slots(venues: tuple[VenueSpec, ...]) -> int:
    return sum(slots_per_venue(venues))


def interleaved_slot_order(venues: tuple[VenueSpec, ...]) -> list[int]:
    """Slot indices 0..N-1 grouped by venue, returned in round-robin venue order."""
    per_venue = slots_per_venue(venues)
    validate_venue_specs(venues)
    ranges: list[list[int]] = []
    start = 0
    for count in per_venue:
        ranges.append(list(range(start, start + count)))
        start += count
    max_len = max(len(r) for r in ranges)
    order: list[int] = []
    for i in range(max_len):
        for block in ranges:
            if i < len(block):
                order.append(block[i])
    return order


def assign_specs_to_table_slots(
    specs: list[TableFixture],
    venues: tuple[VenueSpec, ...],
) -> list[tuple[int, TableFixture]]:
    """Map each session to a physical table slot; one spec per slot per occurrence."""
    num_slots = total_physical_table_slots(venues)
    slot_order = interleaved_slot_order(venues)
    if len(slot_order) != num_slots:
        raise ValueError("interleaved slot order length mismatch")

    by_offset: dict[int, list[TableFixture]] = {}
    for spec in specs:
        by_offset.setdefault(spec.occurrence_weeks_offset, []).append(spec)

    assigned: list[tuple[int, TableFixture]] = []
    for offset in sorted(by_offset):
        group = by_offset[offset]
        if len(group) > num_slots:
            raise ValueError(
                f"occurrence offset {offset} needs {len(group)} tables but only "
                f"{num_slots} physical slots exist"
            )
        for index, spec in enumerate(group):
            assigned.append((slot_order[index], spec))
    return assigned


def past_credit_ledger_plan(
    specs: list[TableFixture],
    *,
    gm_credit_per_session: int = 1,
) -> list[tuple[UUID, int]]:
    """One (gm_user_id, amount) row per table that already earned session credit."""
    plan: list[tuple[UUID, int]] = []
    for spec in specs:
        if spec.close_credit_awarded:
            plan.append((spec.gm_user_id, gm_credit_per_session))
    return plan


@dataclass(frozen=True)
class RedemptionSeedItem:
    user_id: UUID
    status: str
    amount: int


@dataclass(frozen=True)
class CreditSeedPlan:
    migration_user_ids: tuple[UUID, ...]
    migration_amount: int
    redemptions: tuple[RedemptionSeedItem, ...]


def build_credit_seed_plan(
    gm_ids: list[UUID],
    specs: list[TableFixture],
    *,
    gm_credit_per_session: int = 1,
    migration_amount: int = 10,
    migration_gm_count: int = 3,
) -> CreditSeedPlan:
    """Ledger migrations and redemptions that keep per-GM balances non-negative."""
    if len(gm_ids) < 5:
        raise ValueError("credit seed plan needs at least five GMs")

    earned: dict[UUID, int] = defaultdict(int)
    for spec in specs:
        if spec.close_credit_awarded:
            earned[spec.gm_user_id] += gm_credit_per_session

    migration_ids = tuple(gm_ids[:migration_gm_count])
    for user_id in migration_ids:
        earned[user_id] += migration_amount

    redemption_defs: list[tuple[str, int, int]] = [
        (GmCreditRedemptionStatus.COMPLETED.value, 4, 0),
        (GmCreditRedemptionStatus.ACCEPTED.value, 3, 1),
        (GmCreditRedemptionStatus.REQUESTED.value, 2, 2),
        (GmCreditRedemptionStatus.REJECTED.value, 2, 3),
        (GmCreditRedemptionStatus.CANCELLED.value, 1, 4),
    ]
    reserve_statuses = {
        GmCreditRedemptionStatus.REQUESTED.value,
        GmCreditRedemptionStatus.ACCEPTED.value,
    }
    completed_status = GmCreditRedemptionStatus.COMPLETED.value

    available = dict(earned)
    redemptions: list[RedemptionSeedItem] = []
    for status, amount, gm_index in redemption_defs:
        user_id = gm_ids[gm_index]
        if status in reserve_statuses or status == completed_status:
            if available[user_id] < amount:
                raise ValueError(
                    f"GM index {gm_index} has {available[user_id]} credits, "
                    f"need {amount} for {status}"
                )
            available[user_id] -= amount
        redemptions.append(
            RedemptionSeedItem(user_id=user_id, status=status, amount=amount)
        )

    requested_by_user: dict[UUID, int] = defaultdict(int)
    for item in redemptions:
        if item.status == GmCreditRedemptionStatus.REQUESTED.value:
            requested_by_user[item.user_id] += 1
    if any(count > 1 for count in requested_by_user.values()):
        raise ValueError("at most one pending redemption per GM")

    return CreditSeedPlan(
        migration_user_ids=migration_ids,
        migration_amount=migration_amount,
        redemptions=tuple(redemptions),
    )


@dataclass(frozen=True)
class SessionEventPlanSummary:
    table_status_changes: int
    booking_confirmed: int
    booking_waitlisted: int
    booking_cancelled: int
    booking_no_show: int


def session_event_plan_summary(specs: list[TableFixture]) -> SessionEventPlanSummary:
    """Expected session-event audit row counts for fixture specs (one no-show per org)."""
    table_status_changes = sum(
        1 for spec in specs if spec.status != NightTableStatus.DRAFT.value
    )
    confirmed = sum(len(spec.confirmed_user_ids) for spec in specs)
    cancelled_today = sum(len(spec.cancelled_today_user_ids) for spec in specs)
    return SessionEventPlanSummary(
        table_status_changes=table_status_changes,
        booking_confirmed=confirmed + cancelled_today,
        booking_waitlisted=sum(len(spec.waiting_user_ids) for spec in specs),
        booking_cancelled=cancelled_today,
        booking_no_show=1,
    )


def _audit_iso(dt: Optional[datetime]) -> Optional[str]:
    if dt is None:
        return None
    return dt.isoformat()


def _table_audit_payload(
    table: NightTable,
    occurrence: Optional[NightOccurrence],
    *,
    status: Optional[str] = None,
) -> dict:
    data = {
        "table_title": table.title,
        "night_table_id": str(table.id),
        "occurrence_starts_at": _audit_iso(occurrence.starts_at if occurrence else None),
    }
    if status is not None:
        data["status"] = status
    return data


def _booking_audit_payload(
    table: NightTable,
    occurrence: Optional[NightOccurrence],
    player: User,
    *,
    status: Optional[str] = None,
    paid: Optional[bool] = None,
    no_show: Optional[bool] = None,
) -> dict:
    data = {
        **_table_audit_payload(table, occurrence),
        "player_name": player.full_name or player.email,
        "player_user_id": str(player.id),
    }
    if status is not None:
        data["status"] = status
    if paid is not None:
        data["paid"] = paid
    if no_show is not None:
        data["no_show"] = no_show
    return data


def _add_audit_log(
    session,
    *,
    organization_id: UUID,
    action: str,
    entity_type: str,
    entity_id: UUID,
    actor_id: Optional[UUID],
    old_data: Optional[dict],
    new_data: Optional[dict],
    created_at: datetime,
) -> None:
    session.add(
        AuditLog(
            id=uuid4(),
            user_id=actor_id,
            organization_id=organization_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            old_data=old_data,
            new_data=new_data,
            created_at=created_at,
        )
    )


async def _backdate_earned_ledger_entries(session, organization_id: UUID) -> None:
    result = await session.execute(
        select(GmCreditLedgerEntry, NightOccurrence)
        .join(NightTable, NightTable.id == GmCreditLedgerEntry.night_table_id)
        .join(NightOccurrence, NightOccurrence.id == NightTable.occurrence_id)
        .where(
            GmCreditLedgerEntry.organization_id == organization_id,
            GmCreditLedgerEntry.entry_type == GmCreditLedgerEntryType.EARNED.value,
        )
    )
    for entry, occurrence in result.all():
        entry.created_at = occurrence.ends_at


async def _apply_seed_credit_transactions(
    session,
    organization_id: UUID,
    *,
    gm_ids: list[UUID],
    session_specs: list[TableFixture],
    org_admin_user_id: UUID,
    now: datetime,
    gm_credit_per_session: int = 1,
) -> None:
    await _backdate_earned_ledger_entries(session, organization_id)

    plan = build_credit_seed_plan(
        gm_ids, session_specs, gm_credit_per_session=gm_credit_per_session
    )
    migration_at = now - timedelta(days=90)
    for user_id in plan.migration_user_ids:
        session.add(
            GmCreditLedgerEntry(
                id=uuid4(),
                organization_id=organization_id,
                user_id=user_id,
                entry_type=GmCreditLedgerEntryType.MIGRATION.value,
                amount=plan.migration_amount,
                night_table_id=None,
                created_at=migration_at,
            )
        )
    await session.flush()

    store = (
        await session.execute(
            select(GmCreditStore).where(
                GmCreditStore.organization_id == organization_id
            )
        )
    ).scalar_one()

    for index, item in enumerate(plan.redemptions):
        created = now - timedelta(days=30 - index * 3)
        redemption = GmCreditRedemption(
            id=uuid4(),
            organization_id=organization_id,
            user_id=item.user_id,
            store_id=store.id,
            amount=item.amount,
            status=item.status,
            created_at=created,
        )
        if item.status == GmCreditRedemptionStatus.ACCEPTED.value:
            redemption.accepted_at = created + timedelta(hours=2)
            redemption.accepted_by_user_id = org_admin_user_id
        elif item.status == GmCreditRedemptionStatus.COMPLETED.value:
            redemption.accepted_at = created + timedelta(hours=1)
            redemption.accepted_by_user_id = org_admin_user_id
            redemption.completed_at = created + timedelta(days=5)
            redemption.completed_by_user_id = org_admin_user_id
        elif item.status == GmCreditRedemptionStatus.REJECTED.value:
            redemption.rejected_at = created + timedelta(hours=4)
            redemption.rejected_by_user_id = org_admin_user_id
        elif item.status == GmCreditRedemptionStatus.CANCELLED.value:
            redemption.cancelled_at = created + timedelta(hours=1)
        session.add(redemption)


async def _apply_seed_session_event_logs(
    session,
    organization_id: UUID,
    *,
    org_admin_user_id: UUID,
    now: datetime,
) -> None:
    rows = await session.execute(
        select(NightTable, NightOccurrence)
        .join(NightOccurrence, NightOccurrence.id == NightTable.occurrence_id)
        .join(NightSeries, NightSeries.id == NightOccurrence.series_id)
        .where(NightSeries.organization_id == organization_id)
    )
    tables_with_occ = list(rows.all())
    if not tables_with_occ:
        return

    table_ids = [table.id for table, _ in tables_with_occ]
    bookings_result = await session.execute(
        select(NightBooking).where(NightBooking.night_table_id.in_(table_ids))
    )
    bookings_by_table: dict[UUID, list[NightBooking]] = defaultdict(list)
    for booking in bookings_result.scalars().all():
        bookings_by_table[booking.night_table_id].append(booking)

    user_ids: set[UUID] = set()
    for table, _ in tables_with_occ:
        user_ids.add(table.created_by_user_id)
        for booking in bookings_by_table.get(table.id, []):
            user_ids.add(booking.user_id)
    users_by_id: dict[UUID, User] = {}
    if user_ids:
        users_result = await session.execute(
            select(User).where(User.id.in_(user_ids))
        )
        users_by_id = {user.id: user for user in users_result.scalars().all()}

    no_show_booking_id: Optional[UUID] = None
    for table, occurrence in tables_with_occ:
        if occurrence.starts_at >= now:
            continue
        if table.status not in (
            NightTableStatus.SESSION_COMPLETED.value,
            NightTableStatus.COMPLETED.value,
            NightTableStatus.ARCHIVED.value,
        ):
            continue
        for booking in bookings_by_table.get(table.id, []):
            if (
                booking.status == NightBookingStatus.CONFIRMED.value
                and not booking.paid
                and no_show_booking_id is None
            ):
                booking.no_show = True
                no_show_booking_id = booking.id
                break
        if no_show_booking_id is not None:
            break

    for table, occurrence in tables_with_occ:
        if table.status == NightTableStatus.DRAFT.value:
            continue

        is_past = occurrence.starts_at < now
        if is_past:
            status_at = occurrence.ends_at
        else:
            status_at = occurrence.starts_at - timedelta(days=3)

        _add_audit_log(
            session,
            organization_id=organization_id,
            action="table.status_changed",
            entity_type="night_table",
            entity_id=table.id,
            actor_id=table.created_by_user_id,
            old_data=_table_audit_payload(
                table, occurrence, status=NightTableStatus.DRAFT.value
            ),
            new_data=_table_audit_payload(table, occurrence, status=table.status),
            created_at=status_at,
        )

        for booking in bookings_by_table.get(table.id, []):
            player = users_by_id.get(booking.user_id)
            if player is None:
                continue

            if booking.status == NightBookingStatus.CONFIRMED.value:
                signup_at = occurrence.starts_at - timedelta(days=5)
                _add_audit_log(
                    session,
                    organization_id=organization_id,
                    action="booking.confirmed",
                    entity_type="night_booking",
                    entity_id=booking.id,
                    actor_id=booking.user_id,
                    old_data=None,
                    new_data=_booking_audit_payload(
                        table,
                        occurrence,
                        player,
                        status=NightBookingStatus.CONFIRMED.value,
                    ),
                    created_at=signup_at,
                )
                if booking.no_show:
                    _add_audit_log(
                        session,
                        organization_id=organization_id,
                        action="booking.no_show",
                        entity_type="night_booking",
                        entity_id=booking.id,
                        actor_id=org_admin_user_id,
                        old_data=_booking_audit_payload(
                            table,
                            occurrence,
                            player,
                            paid=False,
                            no_show=False,
                        ),
                        new_data=_booking_audit_payload(
                            table,
                            occurrence,
                            player,
                            paid=False,
                            no_show=True,
                        ),
                        created_at=occurrence.ends_at,
                    )
            elif booking.status == NightBookingStatus.WAITING_LIST.value:
                wait_at = occurrence.starts_at - timedelta(days=4)
                _add_audit_log(
                    session,
                    organization_id=organization_id,
                    action="booking.waitlisted",
                    entity_type="night_booking",
                    entity_id=booking.id,
                    actor_id=booking.user_id,
                    old_data=None,
                    new_data=_booking_audit_payload(
                        table,
                        occurrence,
                        player,
                        status=NightBookingStatus.WAITING_LIST.value,
                    ),
                    created_at=wait_at,
                )
            elif booking.status == NightBookingStatus.CANCELLED.value:
                signup_at = occurrence.starts_at - timedelta(days=6)
                _add_audit_log(
                    session,
                    organization_id=organization_id,
                    action="booking.confirmed",
                    entity_type="night_booking",
                    entity_id=booking.id,
                    actor_id=booking.user_id,
                    old_data=None,
                    new_data=_booking_audit_payload(
                        table,
                        occurrence,
                        player,
                        status=NightBookingStatus.CONFIRMED.value,
                    ),
                    created_at=signup_at,
                )
                _add_audit_log(
                    session,
                    organization_id=organization_id,
                    action="booking.cancelled",
                    entity_type="night_booking",
                    entity_id=booking.id,
                    actor_id=booking.user_id,
                    old_data=_booking_audit_payload(
                        table,
                        occurrence,
                        player,
                        status=NightBookingStatus.CONFIRMED.value,
                    ),
                    new_data=_booking_audit_payload(
                        table,
                        occurrence,
                        player,
                        status=NightBookingStatus.CANCELLED.value,
                    ),
                    created_at=now,
                )


def build_past_week_session_tables(
    gm_ids: list[UUID],
    player_ids: list[UUID],
    *,
    occurrence_weeks_offset: int,
    system_ids: list[UUID],
    title_index_offset: int = 0,
) -> list[TableFixture]:
    """One hosted past table per GM; each player appears on exactly one table."""
    if not gm_ids:
        raise ValueError("past week seed requires at least one GM")
    if not player_ids:
        raise ValueError("past week seed requires at least one player")

    n_gms = len(gm_ids)
    n_players = len(player_ids)
    base, remainder = divmod(n_players, n_gms)

    tables: list[TableFixture] = []
    cursor = 0
    for gm_index, gm_id in enumerate(gm_ids):
        seats = base + (1 if gm_index < remainder else 0)
        confirmed = player_ids[cursor : cursor + seats]
        cursor += seats
        if not confirmed:
            continue

        status = _PAST_SESSION_STATUSES[gm_index % len(_PAST_SESSION_STATUSES)]
        title = _PAST_SESSION_TITLES[
            (gm_index + title_index_offset) % len(_PAST_SESSION_TITLES)
        ]
        system_id = system_ids[gm_index % len(system_ids)]
        paid_count = max(1, len(confirmed) // 2)
        if status == NightTableStatus.COMPLETED.value:
            paid_ids = list(confirmed)
        else:
            paid_ids = list(confirmed[:paid_count])

        tables.append(
            TableFixture(
                title=title,
                description="Past session for history and admin records.",
                gm_user_id=gm_id,
                game_system_id=system_id,
                max_players=len(confirmed),
                language="nl" if gm_index % 2 else "en",
                occurrence_weeks_offset=occurrence_weeks_offset,
                status=status,
                close_credit_awarded=True,
                confirmed_user_ids=list(confirmed),
                paid_user_ids=paid_ids,
            )
        )

    if cursor != n_players:
        raise ValueError("past week player allocation did not consume all players")
    return tables


def past_week_coverage_snapshot(
    gm_ids: list[UUID],
    player_ids: list[UUID],
    *,
    occurrence_weeks_offset: int,
    system_ids: list[UUID],
    title_index_offset: int = 0,
) -> tuple[set[UUID], set[UUID]]:
    """Return (hosted_gm_ids, booked_player_ids) for a generated past week."""
    tables = build_past_week_session_tables(
        gm_ids,
        player_ids,
        occurrence_weeks_offset=occurrence_weeks_offset,
        system_ids=system_ids,
        title_index_offset=title_index_offset,
    )
    hosted = {t.gm_user_id for t in tables}
    booked: set[UUID] = set()
    for table in tables:
        if booked.intersection(table.confirmed_user_ids):
            raise ValueError("duplicate player booking in past week snapshot")
        booked.update(table.confirmed_user_ids)
    return hosted, booked


def load_rpg_system_names() -> list[tuple[str, str]]:
    """Return (display name, normalized name) from the RPG system catalog."""
    seen: dict[str, str] = {}
    specs: list[tuple[str, str]] = []
    for raw in _RPG_SYSTEMS_FILE.read_text(encoding="utf-8").splitlines():
        name = raw.strip()
        if not name or name.startswith("#"):
            continue
        normalized = normalize_game_system_name(name)
        if not normalized:
            raise ValueError(f"RPG system name normalizes to empty: {name!r}")
        previous = seen.get(normalized)
        if previous is not None:
            raise ValueError(
                f"Duplicate RPG system after normalize: {name!r} and {previous!r}"
            )
        seen[normalized] = name
        specs.append((name, normalized))
    required = _IMAGE_KEYS
    missing = [key for key in required if key not in seen]
    if missing:
        raise ValueError(f"RPG system catalog is missing {', '.join(missing)}")
    return specs


async def seed_game_systems(session) -> dict[str, UUID]:
    by_key: dict[str, UUID] = {}
    for name, normalized in load_rpg_system_names():
        external_url = _SEED_IMAGE_URLS.get(normalized)
        system = GameSystem(
            id=uuid4(),
            name=name,
            normalized_name=normalized,
            image_external_url=external_url,
        )
        session.add(system)
        by_key[normalized] = system.id
    await session.flush()
    return by_key


def _next_weekday(today, weekday: int):
    """First series weekday strictly after today (if today matches, use next week)."""
    days_ahead = (weekday - today.weekday()) % 7 or 7
    return today + timedelta(days=days_ahead)


LEIDEN_ORG_SLUG = "leiden-rpg-nights"
HAGUE_ORG_SLUG = "haagse-spelavond"
LEIDEN_SERIES_NAME = "Wednesday RPG Night"
HAGUE_SERIES_NAME = "Thursday Game Night"
LEIDEN_ADULT_SERIES_NAME = "Friday 18+ Night"
HAGUE_ADULT_SERIES_NAME = "Saturday 18+ Night"
PRIVATE_ORG_SLUG = "besloten-kelder"
PRIVATE_SERIES_NAME = "Monday Kelder Night"
PRIVATE_ADULT_SERIES_NAME = "Tuesday 18+ Night"
ADULT_SERIES_MIN_AGE = 18
ADULT_SERIES_PLANTED_TABLE_SLOTS: tuple[int, ...] = (0, 1)
ADULT_SERIES_BLOCKED_TABLE_SLOT = 2
ADULT_SERIES_BLOCKED_ROOM_FIRST_TABLE_SLOT = 3
ADULT_SERIES_BLOCKED_VENUE_FIRST_TABLE_SLOT = 6


@dataclass(frozen=True)
class AdultSeriesClosurePlan:
    planted_table_slots: tuple[int, ...]
    blocked_room_table_slot: int
    blocked_room_first_table_slot: int
    blocked_venue_first_table_slot: int


def adult_series_closure_plan() -> AdultSeriesClosurePlan:
    """Closure targets for the 18+ night on the standard two-venue layout."""
    return AdultSeriesClosurePlan(
        planted_table_slots=ADULT_SERIES_PLANTED_TABLE_SLOTS,
        blocked_room_table_slot=ADULT_SERIES_BLOCKED_TABLE_SLOT,
        blocked_room_first_table_slot=ADULT_SERIES_BLOCKED_ROOM_FIRST_TABLE_SLOT,
        blocked_venue_first_table_slot=ADULT_SERIES_BLOCKED_VENUE_FIRST_TABLE_SLOT,
    )


def validate_adult_series_closure_plan(
    venues: tuple[VenueSpec, ...],
    specs: list[TableFixture],
) -> AdultSeriesClosurePlan:
    """Ensure planted tables and closure targets do not overlap."""
    plan = adult_series_closure_plan()
    if len(specs) != len(plan.planted_table_slots):
        raise ValueError("18+ series expects two table fixtures")
    validate_venue_specs(venues)
    num_slots = total_physical_table_slots(venues)
    all_slots = {
        plan.blocked_room_table_slot,
        plan.blocked_room_first_table_slot,
        plan.blocked_venue_first_table_slot,
        *plan.planted_table_slots,
    }
    for slot in all_slots:
        if slot < 0 or slot >= num_slots:
            raise ValueError(f"slot {slot} out of range for venue layout")
    planted = set(plan.planted_table_slots)
    if plan.blocked_room_table_slot in planted:
        raise ValueError("blocked table overlaps planted tables")
    room_slots = set(
        range(
            plan.blocked_room_first_table_slot,
            plan.blocked_room_first_table_slot + MAX_TABLES_PER_ROOM,
        )
    )
    if planted.intersection(room_slots):
        raise ValueError("blocked room overlaps planted tables")
    per_venue = slots_per_venue(venues)
    venue_b_start = plan.blocked_venue_first_table_slot
    venue_b_slots = set(range(venue_b_start, venue_b_start + per_venue[1]))
    if planted.intersection(venue_b_slots):
        raise ValueError("blocked venue overlaps planted tables")
    for spec in specs:
        if spec.min_age is None or spec.min_age < ADULT_SERIES_MIN_AGE:
            raise ValueError("18+ series fixtures require min_age >= 18")
    return plan


def adult_series_slot_assignments(
    specs: list[TableFixture],
) -> list[tuple[int, TableFixture]]:
    slots = ADULT_SERIES_PLANTED_TABLE_SLOTS
    if len(specs) != len(slots):
        raise ValueError("18+ series expects two table fixtures")
    return list(zip(slots, specs))


def build_leiden_adult_series_specs(
    gm_ids: list[UUID],
    player_ids: list[UUID],
    systems: dict[str, UUID],
) -> list[TableFixture]:
    """Two hosted tables for the Friday 18+ series (next occurrence only)."""
    coc = systems["call of cthulhu"]
    blades = systems["blades in the dark"]
    return [
        TableFixture(
            title="After Dark: Blood Bath",
            description="Mature horror one-shot on the 18+ series night.",
            gm_user_id=gm_ids[0],
            game_system_id=coc,
            max_players=4,
            min_age=ADULT_SERIES_MIN_AGE,
            language="nl",
            confirmed_user_ids=player_ids[0:2],
        ),
        TableFixture(
            title="Shades of the Docks",
            description="Adult-rated blades campaign table.",
            gm_user_id=gm_ids[1],
            game_system_id=blades,
            max_players=5,
            min_age=ADULT_SERIES_MIN_AGE,
            language="en",
            confirmed_user_ids=player_ids[2:4],
        ),
    ]


def build_hague_adult_series_specs(
    gm_ids: list[UUID],
    player_ids: list[UUID],
    systems: dict[str, UUID],
) -> list[TableFixture]:
    """Two hosted tables for the Saturday 18+ series (next occurrence only)."""
    coc = systems["call of cthulhu"]
    pf2 = systems["pathfinder 2e"]
    return [
        TableFixture(
            title="Midnight Investigation",
            description="Call of Cthulhu on the 18+ series night.",
            gm_user_id=gm_ids[0],
            game_system_id=coc,
            max_players=4,
            min_age=ADULT_SERIES_MIN_AGE,
            language="en",
            confirmed_user_ids=player_ids[0:2],
        ),
        TableFixture(
            title="Arena of Thorns",
            description="Pathfinder with mature themes.",
            gm_user_id=gm_ids[1],
            game_system_id=pf2,
            max_players=4,
            min_age=ADULT_SERIES_MIN_AGE,
            language="nl",
            confirmed_user_ids=player_ids[2:4],
        ),
    ]


def build_leiden_upcoming_specs(
    gm_ids: list[UUID],
    player_ids: list[UUID],
    systems: dict[str, UUID],
) -> list[TableFixture]:
    """Scenario tables for the next open Leiden night (occurrence offset 0)."""
    dnd = systems["dungeons and dragons 5e"]
    coc = systems["call of cthulhu"]
    pf2 = systems["pathfinder 2e"]
    blades = systems["blades in the dark"]
    return [
        TableFixture(
            title="West Marches",
            description="Drop-in exploration. No bookings yet.",
            gm_user_id=gm_ids[0],
            game_system_id=dnd,
            max_players=5,
            language="en",
        ),
        TableFixture(
            title="Open Table",
            description="Pathfinder intro. Seats still open.",
            gm_user_id=gm_ids[1],
            game_system_id=pf2,
            max_players=4,
            language="nl",
        ),
        TableFixture(
            title="The Haunting",
            description="Introductory scenario, two seats taken.",
            gm_user_id=gm_ids[2],
            game_system_id=coc,
            max_players=4,
            min_age=18,
            language="nl",
            confirmed_user_ids=player_ids[0:2],
            paid_user_ids=player_ids[0:1],
        ),
        TableFixture(
            title="Blades: The Leiden Score",
            description="Halfway booked heist.",
            gm_user_id=gm_ids[3],
            game_system_id=blades,
            max_players=6,
            language="en",
            confirmed_user_ids=player_ids[2:5],
            paid_user_ids=player_ids[2:4],
        ),
        TableFixture(
            title="Storm King's Thunder",
            description="Full table with two players waiting.",
            gm_user_id=gm_ids[4],
            game_system_id=dnd,
            max_players=5,
            language="en",
            confirmed_user_ids=player_ids[5:10],
            waiting_user_ids=player_ids[10:12],
            paid_user_ids=player_ids[5:8],
        ),
        TableFixture(
            title="Untitled Horror One-Shot",
            description="Draft proposal, not yet published.",
            gm_user_id=gm_ids[5],
            game_system_id=coc,
            max_players=4,
            min_age=18,
            language="en",
            status=NightTableStatus.DRAFT.value,
        ),
        TableFixture(
            title="Cancelled Pub Crawl",
            description="GM called off this table.",
            gm_user_id=gm_ids[6],
            game_system_id=pf2,
            max_players=4,
            language="nl",
            status=NightTableStatus.CANCELLED.value,
        ),
        TableFixture(
            title="Curse of Strahd",
            description="Filled this morning. One player cancelled today.",
            gm_user_id=gm_ids[5],
            game_system_id=dnd,
            max_players=5,
            language="en",
            confirmed_user_ids=player_ids[12:16],
            cancelled_today_user_ids=player_ids[16:17],
            paid_user_ids=player_ids[12:15],
        ),
        TableFixture(
            title="Edge of Darkness",
            description="Was full. A cancellation earlier today opened one seat.",
            gm_user_id=gm_ids[6],
            game_system_id=coc,
            max_players=4,
            min_age=18,
            language="nl",
            confirmed_user_ids=player_ids[17:20],
            cancelled_today_user_ids=player_ids[20:21],
            paid_user_ids=player_ids[17:19],
        ),
    ]


def build_hague_upcoming_specs(
    gm_ids: list[UUID],
    player_ids: list[UUID],
    systems: dict[str, UUID],
) -> list[TableFixture]:
    """Scenario tables for the next open Haagse night (occurrence offset 0)."""
    dnd = systems["dungeons and dragons 5e"]
    coc = systems["call of cthulhu"]
    pf2 = systems["pathfinder 2e"]
    blades = systems["blades in the dark"]
    return [
        TableFixture(
            title="Open Adventure",
            description="Empty table, seats still open.",
            gm_user_id=gm_ids[0],
            game_system_id=dnd,
            max_players=5,
            language="nl",
        ),
        TableFixture(
            title="One-Shot Sandbox",
            description="Published with no players yet.",
            gm_user_id=gm_ids[1],
            game_system_id=pf2,
            max_players=4,
            language="en",
        ),
        TableFixture(
            title="Candlekeep Heist",
            description="Two seats taken, three still open.",
            gm_user_id=gm_ids[2],
            game_system_id=dnd,
            max_players=5,
            language="en",
            confirmed_user_ids=player_ids[0:2],
        ),
        TableFixture(
            title="The Blades Score",
            description="Halfway booked.",
            gm_user_id=gm_ids[3],
            game_system_id=blades,
            max_players=6,
            language="nl",
            confirmed_user_ids=player_ids[2:5],
        ),
        TableFixture(
            title="Tomb of Annihilation",
            description="Full table with two players on the waitlist.",
            gm_user_id=gm_ids[4],
            game_system_id=dnd,
            max_players=5,
            language="en",
            confirmed_user_ids=player_ids[5:10],
            waiting_user_ids=player_ids[10:12],
        ),
        TableFixture(
            title="Horror at the Museum",
            description="Small table with two seats taken so far.",
            gm_user_id=gm_ids[5],
            game_system_id=coc,
            max_players=4,
            language="nl",
            confirmed_user_ids=player_ids[12:14],
        ),
    ]


def build_private_upcoming_specs(
    gm_ids: list[UUID],
    player_ids: list[UUID],
    systems: dict[str, UUID],
) -> list[TableFixture]:
    """Scenario tables for the next open private-club night (occurrence offset 0)."""
    dnd = systems["dungeons and dragons 5e"]
    coc = systems["call of cthulhu"]
    pf2 = systems["pathfinder 2e"]
    blades = systems["blades in the dark"]
    return [
        TableFixture(
            title="Members' Open Table",
            description="Invite-only night. No bookings yet.",
            gm_user_id=gm_ids[0],
            game_system_id=dnd,
            max_players=5,
            language="nl",
        ),
        TableFixture(
            title="Dungeon Delve",
            description="Published with seats still open.",
            gm_user_id=gm_ids[1],
            game_system_id=pf2,
            max_players=4,
            language="en",
        ),
        TableFixture(
            title="Whispers in the Canal",
            description="Two members confirmed.",
            gm_user_id=gm_ids[2],
            game_system_id=coc,
            max_players=4,
            min_age=18,
            language="nl",
            confirmed_user_ids=player_ids[0:2],
        ),
        TableFixture(
            title="Crew of the Docks",
            description="Halfway booked heist table.",
            gm_user_id=gm_ids[3],
            game_system_id=blades,
            max_players=6,
            language="en",
            confirmed_user_ids=player_ids[2:5],
        ),
        TableFixture(
            title="Lost Mine",
            description="Full table with two members on the waitlist.",
            gm_user_id=gm_ids[4],
            game_system_id=dnd,
            max_players=5,
            language="nl",
            confirmed_user_ids=player_ids[5:10],
            waiting_user_ids=player_ids[10:12],
        ),
        TableFixture(
            title="Depths of Yuggoth",
            description="Mature one-shot with two members seated so far.",
            gm_user_id=gm_ids[5],
            game_system_id=coc,
            max_players=4,
            min_age=18,
            language="nl",
            confirmed_user_ids=player_ids[12:14],
        ),
    ]


def build_private_adult_series_specs(
    gm_ids: list[UUID],
    player_ids: list[UUID],
    systems: dict[str, UUID],
) -> list[TableFixture]:
    """Two hosted tables for the private club 18+ series."""
    coc = systems["call of cthulhu"]
    pf2 = systems["pathfinder 2e"]
    return [
        TableFixture(
            title="Restricted Reading",
            description="Mature horror for members only.",
            gm_user_id=gm_ids[0],
            game_system_id=coc,
            max_players=4,
            min_age=ADULT_SERIES_MIN_AGE,
            language="nl",
            confirmed_user_ids=player_ids[0:2],
        ),
        TableFixture(
            title="Red Covenant",
            description="Adult-rated Pathfinder on the 18+ series.",
            gm_user_id=gm_ids[1],
            game_system_id=pf2,
            max_players=4,
            min_age=ADULT_SERIES_MIN_AGE,
            language="en",
            confirmed_user_ids=player_ids[2:4],
        ),
    ]


async def _load_physical_tables_in_slot_order(
    session,
    organization_id: UUID,
    venues: tuple[VenueSpec, ...],
) -> list[RoomTable]:
    """Return room tables in the same slot order as initial seed layout."""
    validate_venue_specs(venues)
    physical: list[RoomTable] = []
    for venue_spec in venues:
        venue_result = await session.execute(
            select(Venue).where(
                Venue.organization_id == organization_id,
                Venue.name == venue_spec.name,
            )
        )
        venue = venue_result.scalar_one_or_none()
        if venue is None:
            raise ValueError(f"venue not found for roll-forward: {venue_spec.name!r}")
        for room_spec in venue_spec.rooms:
            room_result = await session.execute(
                select(Room).where(
                    Room.venue_id == venue.id,
                    Room.name == room_spec.name,
                )
            )
            room = room_result.scalar_one_or_none()
            if room is None:
                raise ValueError(
                    f"room not found for roll-forward: {venue_spec.name} / {room_spec.name}"
                )
            tables_result = await session.execute(
                select(RoomTable)
                .where(RoomTable.room_id == room.id)
                .order_by(RoomTable.label)
            )
            room_tables = list(tables_result.scalars().all())
            if len(room_tables) != room_spec.table_count:
                raise ValueError(
                    f"room table count mismatch for {venue_spec.name} / {room_spec.name}"
                )
            physical.extend(room_tables)
    if len(physical) != total_physical_table_slots(venues):
        raise ValueError("physical table count does not match layout")
    return physical


async def _user_ids_by_emails(session, emails: list[str]) -> list[UUID]:
    ids: list[UUID] = []
    for email in emails:
        result = await session.execute(select(User).where(User.email == email))
        user = result.scalar_one_or_none()
        if user is None:
            raise ValueError(f"fixture user not found: {email}")
        ids.append(user.id)
    return ids


async def _game_systems_map(session) -> dict[str, UUID]:
    result = await session.execute(select(GameSystem))
    by_key: dict[str, UUID] = {}
    for system in result.scalars().all():
        by_key[system.normalized_name] = system.id
    for key in _IMAGE_KEYS:
        if key not in by_key:
            raise ValueError(f"game system missing for roll-forward: {key!r}")
    return by_key


async def _occurrence_table_count(session, occurrence_id: UUID) -> int:
    return int(
        await session.scalar(
            select(func.count())
            .select_from(NightTable)
            .where(NightTable.occurrence_id == occurrence_id)
        )
        or 0
    )


async def _get_or_create_occurrence(
    session,
    series: NightSeries,
    target_date,
    tz_name: str,
) -> NightOccurrence:
    starts_at, ends_at = occurrence_bounds_for_date(
        tz_name,
        target_date,
        series.local_start_time,
        series.local_end_time,
    )
    result = await session.execute(
        select(NightOccurrence).where(
            NightOccurrence.series_id == series.id,
            NightOccurrence.starts_at == starts_at,
        )
    )
    occurrence = result.scalar_one_or_none()
    if occurrence is not None:
        return occurrence
    occurrence = NightOccurrence(
        id=uuid4(),
        series_id=series.id,
        starts_at=starts_at,
        ends_at=ends_at,
        status=NightOccurrenceStatus.SCHEDULED.value,
    )
    session.add(occurrence)
    await session.flush()
    return occurrence


async def _plant_upcoming_on_next_week(
    session,
    organization_id: UUID,
    *,
    org_slug: str,
    series_name: str,
    venues: tuple[VenueSpec, ...],
    gm_emails: list[str],
    player_emails: list[str],
    build_upcoming,
) -> bool:
    """Plant scenario tables on the next open night. Returns True if tables were added."""
    org = await session.get(Organization, organization_id)
    if org is None or org.slug != org_slug:
        return False

    series_result = await session.execute(
        select(NightSeries).where(
            NightSeries.organization_id == organization_id,
            NightSeries.name == series_name,
        )
    )
    series = series_result.scalar_one_or_none()
    if series is None or series.weekday is None:
        return False

    tz_name = org.timezone or "Europe/Amsterdam"
    tz = ZoneInfo(tz_name)
    today = datetime.now(tz=tz).date()
    target_date = _next_weekday(today, series.weekday)

    occurrence = await _get_or_create_occurrence(session, series, target_date, tz_name)
    if await _occurrence_table_count(session, occurrence.id) > 0:
        return False

    gm_ids = await _user_ids_by_emails(session, gm_emails)
    player_ids = await _user_ids_by_emails(session, player_emails)
    systems = await _game_systems_map(session)
    upcoming_specs = build_upcoming(gm_ids, player_ids, systems)
    if any(spec.occurrence_weeks_offset != 0 for spec in upcoming_specs):
        raise ValueError("roll-forward upcoming specs must use occurrence offset 0")

    physical_tables = await _load_physical_tables_in_slot_order(
        session, organization_id, venues
    )
    assignments = assign_specs_to_table_slots(upcoming_specs, venues)
    now = datetime.now(timezone.utc)
    for slot_index, spec in assignments:
        await _plant_table(
            session,
            organization_id,
            occurrence,
            physical_tables[slot_index],
            spec,
            now=now,
            gm_credit_per_session=0,
        )
    return True


_ROLL_FORWARD_FIXTURES: tuple[dict, ...] = (
    {
        "slug": LEIDEN_ORG_SLUG,
        "label": "Leiden RPG Nights",
        "series_name": LEIDEN_SERIES_NAME,
        "venues": LEIDEN_VENUE_SPECS,
        "gm_emails": [f"gm{i}@example.com" for i in range(1, 8)],
        "player_emails": [f"player{i}@example.com" for i in range(1, 22)],
        "build_upcoming": build_leiden_upcoming_specs,
    },
    {
        "slug": HAGUE_ORG_SLUG,
        "label": "Haagse Spelavond",
        "series_name": HAGUE_SERIES_NAME,
        "venues": HAGUE_VENUE_SPECS,
        "gm_emails": [f"gm{i}@haagsespelavond.nl" for i in range(1, 7)],
        "player_emails": [f"player{i}@haagsespelavond.nl" for i in range(1, 15)],
        "build_upcoming": build_hague_upcoming_specs,
    },
    {
        "slug": PRIVATE_ORG_SLUG,
        "label": "De Besloten Kelder",
        "series_name": PRIVATE_SERIES_NAME,
        "venues": PRIVATE_VENUE_SPECS,
        "gm_emails": [f"gm{i}@beslotenkelder.nl" for i in range(1, 7)],
        "player_emails": [f"player{i}@beslotenkelder.nl" for i in range(1, 15)],
        "build_upcoming": build_private_upcoming_specs,
    },
)


async def roll_forward_next_week(session) -> None:
    """Add scenario tables to the next open night for fixture orgs when that night is empty."""
    for fixture in _ROLL_FORWARD_FIXTURES:
        result = await session.execute(
            select(Organization).where(Organization.slug == fixture["slug"])
        )
        organization = result.scalar_one_or_none()
        if organization is None:
            continue

        planted = await _plant_upcoming_on_next_week(
            session,
            organization.id,
            org_slug=fixture["slug"],
            series_name=fixture["series_name"],
            venues=fixture["venues"],
            gm_emails=fixture["gm_emails"],
            player_emails=fixture["player_emails"],
            build_upcoming=fixture["build_upcoming"],
        )

        if planted:
            print(f"Planted next-week scenario tables for {fixture['label']}.")
        else:
            print(f"No change for {fixture['label']} (next open night already has tables).")


async def _plant_table(
    session,
    organization_id: UUID,
    occurrence: NightOccurrence,
    room_table: RoomTable,
    spec: TableFixture,
    *,
    now: datetime,
    gm_credit_per_session: int = 1,
) -> None:
    published = spec.status == NightTableStatus.PUBLISHED.value
    confirmed = len(spec.confirmed_user_ids)
    if published:
        if confirmed > spec.max_players:
            raise ValueError(f"{spec.title} has more confirmed players than seats")
        if spec.cancelled_today_user_ids and confirmed >= spec.max_players:
            raise ValueError(f"{spec.title} is still full after today's cancellation")
        if spec.waiting_user_ids and confirmed < spec.max_players:
            raise ValueError(f"{spec.title} has a waitlist while seats are still open")
    involved = (
        set(spec.confirmed_user_ids)
        | set(spec.cancelled_today_user_ids)
        | set(spec.waiting_user_ids)
    )
    if len(involved) != (
        len(spec.confirmed_user_ids)
        + len(spec.cancelled_today_user_ids)
        + len(spec.waiting_user_ids)
    ):
        raise ValueError(f"{spec.title} lists the same user more than once")
    unknown_paid = set(spec.paid_user_ids) - set(spec.confirmed_user_ids)
    if unknown_paid:
        raise ValueError(f"{spec.title} marks a non-confirmed player as paid")

    was_full_today = bool(spec.cancelled_today_user_ids) or confirmed >= spec.max_players
    cancelled_at = spec.cancelled_at
    if spec.status == NightTableStatus.CANCELLED.value and cancelled_at is None:
        cancelled_at = now

    night_table = NightTable(
        id=uuid4(),
        occurrence_id=occurrence.id,
        room_table_id=room_table.id,
        game_system_id=spec.game_system_id,
        created_by_user_id=spec.gm_user_id,
        title=spec.title,
        description=spec.description,
        language=spec.language,
        min_age=spec.min_age,
        min_players=spec.min_players,
        max_players=spec.max_players,
        max_waitlist=2,
        status=spec.status,
        cancelled_at=cancelled_at,
        room_table_reserved_at=now if published else None,
        last_full_at=now if (published and was_full_today) else None,
        close_credit_awarded=spec.close_credit_awarded,
    )
    session.add(night_table)
    await session.flush()

    if spec.close_credit_awarded and gm_credit_per_session > 0:
        session.add(
            GmCreditLedgerEntry(
                id=uuid4(),
                organization_id=organization_id,
                user_id=spec.gm_user_id,
                entry_type=GmCreditLedgerEntryType.EARNED.value,
                amount=gm_credit_per_session,
                night_table_id=night_table.id,
            )
        )

    paid = set(spec.paid_user_ids)
    for user_id in spec.confirmed_user_ids:
        session.add(
            NightBooking(
                id=uuid4(),
                night_table_id=night_table.id,
                user_id=user_id,
                status=NightBookingStatus.CONFIRMED.value,
                paid=user_id in paid,
            )
        )
    for user_id in spec.waiting_user_ids:
        session.add(
            NightBooking(
                id=uuid4(),
                night_table_id=night_table.id,
                user_id=user_id,
                status=NightBookingStatus.WAITING_LIST.value,
            )
        )
    for user_id in spec.cancelled_today_user_ids:
        session.add(
            NightBooking(
                id=uuid4(),
                night_table_id=night_table.id,
                user_id=user_id,
                status=NightBookingStatus.CANCELLED.value,
            )
        )


async def _create_physical_tables(
    session,
    organization_id: UUID,
    venues: tuple[VenueSpec, ...],
) -> list[RoomTable]:
    """Persist venues/rooms and return physical tables in slot index order."""
    validate_venue_specs(venues)
    physical: list[RoomTable] = []
    for venue_spec in venues:
        venue = Venue(
            id=uuid4(),
            organization_id=organization_id,
            name=venue_spec.name,
            address=venue_spec.address,
        )
        session.add(venue)
        for room_spec in venue_spec.rooms:
            room = Room(id=uuid4(), venue_id=venue.id, name=room_spec.name)
            session.add(room)
            for index in range(1, room_spec.table_count + 1):
                room_table = RoomTable(id=uuid4(), room_id=room.id, label=f"T{index}")
                session.add(room_table)
                physical.append(room_table)
    await session.flush()
    if len(physical) != total_physical_table_slots(venues):
        raise ValueError("physical table count does not match layout")
    return physical


async def _plant_series_sessions(
    session,
    organization_id: UUID,
    *,
    venues: tuple[VenueSpec, ...],
    physical_tables: list[RoomTable],
    series_name: str,
    weekday: int,
    session_specs: list[TableFixture],
    now: datetime,
    gm_credit_per_session: int = 1,
    series_min_age: int | None = None,
    slot_assignments: list[tuple[int, TableFixture]] | None = None,
) -> dict[int, NightOccurrence]:
    if slot_assignments is None:
        slot_assignments = assign_specs_to_table_slots(session_specs, venues)
    seated = [
        (physical_tables[slot_index], spec) for slot_index, spec in slot_assignments
    ]

    series = NightSeries(
        id=uuid4(),
        organization_id=organization_id,
        name=series_name,
        local_start_time=time(19, 0),
        local_end_time=time(23, 0),
        frequency=NightSeriesFrequency.WEEKLY.value,
        weekday=weekday,
        min_age=series_min_age,
    )
    session.add(series)
    await session.flush()

    org = await session.get(Organization, organization_id)
    tz_name = org.timezone if org else "Europe/Amsterdam"
    tz = ZoneInfo(tz_name)
    today = datetime.now(tz=tz).date()
    base_night = _next_weekday(today, weekday)

    offsets = {spec.occurrence_weeks_offset for _, spec in seated}
    occurrences: dict[int, NightOccurrence] = {}
    for offset in sorted(offsets):
        night_date = base_night + timedelta(weeks=offset)
        starts_at, ends_at = occurrence_bounds_for_date(
            tz_name,
            night_date,
            series.local_start_time,
            series.local_end_time,
        )
        occurrence = NightOccurrence(
            id=uuid4(),
            series_id=series.id,
            starts_at=starts_at,
            ends_at=ends_at,
            status=NightOccurrenceStatus.SCHEDULED.value,
        )
        session.add(occurrence)
        occurrences[offset] = occurrence
    await session.flush()

    for room_table, spec in seated:
        occurrence = occurrences[spec.occurrence_weeks_offset]
        await _plant_table(
            session,
            organization_id,
            occurrence,
            room_table,
            spec,
            now=now,
            gm_credit_per_session=gm_credit_per_session,
        )
    return occurrences


async def _seed_adult_series_resource_blocks(
    session,
    occurrence_id: UUID,
    physical_tables: list[RoomTable],
) -> None:
    plan = adult_series_closure_plan()
    venue_room = await session.get(
        Room, physical_tables[plan.blocked_venue_first_table_slot].room_id
    )
    if venue_room is None:
        raise ValueError("venue room missing for resource block seed")
    session.add_all(
        [
            NightResourceBlock(
                id=uuid4(),
                occurrence_id=occurrence_id,
                room_table_id=physical_tables[plan.blocked_room_table_slot].id,
            ),
            NightResourceBlock(
                id=uuid4(),
                occurrence_id=occurrence_id,
                room_id=physical_tables[plan.blocked_room_first_table_slot].room_id,
            ),
            NightResourceBlock(
                id=uuid4(),
                occurrence_id=occurrence_id,
                venue_id=venue_room.venue_id,
            ),
        ]
    )
    await session.flush()


async def _seed_org_nights(
    session,
    organization_id: UUID,
    *,
    venues: tuple[VenueSpec, ...],
    series_name: str,
    weekday: int,
    session_specs: list[TableFixture],
    adult_series_name: str,
    adult_weekday: int,
    adult_session_specs: list[TableFixture],
    gm_ids: list[UUID],
    org_admin_user_id: UUID,
    gm_credit_per_session: int = 1,
) -> None:
    validate_adult_series_closure_plan(venues, adult_session_specs)
    physical_tables = await _create_physical_tables(session, organization_id, venues)
    now = datetime.now(timezone.utc)

    await _plant_series_sessions(
        session,
        organization_id,
        venues=venues,
        physical_tables=physical_tables,
        series_name=series_name,
        weekday=weekday,
        session_specs=session_specs,
        now=now,
        gm_credit_per_session=gm_credit_per_session,
    )
    adult_occurrences = await _plant_series_sessions(
        session,
        organization_id,
        venues=venues,
        physical_tables=physical_tables,
        series_name=adult_series_name,
        weekday=adult_weekday,
        session_specs=adult_session_specs,
        now=now,
        gm_credit_per_session=0,
        series_min_age=ADULT_SERIES_MIN_AGE,
        slot_assignments=adult_series_slot_assignments(adult_session_specs),
    )
    adult_occurrence = adult_occurrences.get(0)
    if adult_occurrence is None:
        raise ValueError("18+ series seed requires an upcoming occurrence")
    await _seed_adult_series_resource_blocks(
        session, adult_occurrence.id, physical_tables
    )

    await _apply_seed_credit_transactions(
        session,
        organization_id,
        gm_ids=gm_ids,
        session_specs=session_specs,
        org_admin_user_id=org_admin_user_id,
        now=now,
        gm_credit_per_session=gm_credit_per_session,
    )
    await _apply_seed_session_event_logs(
        session,
        organization_id,
        org_admin_user_id=org_admin_user_id,
        now=now,
    )


async def seed_leiden_nights(
    session,
    organization_id: UUID,
    *,
    gm_ids: list[UUID],
    player_ids: list[UUID],
    past_player_ids: list[UUID],
    systems: dict[str, UUID],
    org_admin_user_id: UUID,
) -> None:
    """Next Wednesday at Grotius: occupancy samples, draft/cancelled, and past weeks."""
    dnd = systems["dungeons and dragons 5e"]
    coc = systems["call of cthulhu"]
    pf2 = systems["pathfinder 2e"]
    blades = systems["blades in the dark"]
    rot_systems = [dnd, pf2, coc, blades]
    past_week_tables = build_past_week_session_tables(
        gm_ids,
        past_player_ids,
        occurrence_weeks_offset=-1,
        system_ids=rot_systems,
        title_index_offset=0,
    )
    two_weeks_ago_tables = build_past_week_session_tables(
        gm_ids,
        past_player_ids,
        occurrence_weeks_offset=-2,
        system_ids=rot_systems,
        title_index_offset=3,
    )
    upcoming_specs = build_leiden_upcoming_specs(gm_ids, player_ids, systems)
    session_specs = [
        *upcoming_specs,
        *past_week_tables,
        *two_weeks_ago_tables,
    ]
    await _seed_org_nights(
        session,
        organization_id,
        venues=LEIDEN_VENUE_SPECS,
        series_name=LEIDEN_SERIES_NAME,
        weekday=2,
        session_specs=session_specs,
        adult_series_name=LEIDEN_ADULT_SERIES_NAME,
        adult_weekday=4,
        adult_session_specs=build_leiden_adult_series_specs(
            gm_ids, player_ids, systems
        ),
        gm_ids=gm_ids,
        org_admin_user_id=org_admin_user_id,
    )


async def seed_hague_nights(
    session,
    organization_id: UUID,
    *,
    gm_ids: list[UUID],
    player_ids: list[UUID],
    past_player_ids: list[UUID],
    systems: dict[str, UUID],
    org_admin_user_id: UUID,
) -> None:
    """Next Thursday: empty, partial, and tables that filled then lost a seat today."""
    dnd = systems["dungeons and dragons 5e"]
    coc = systems["call of cthulhu"]
    pf2 = systems["pathfinder 2e"]
    blades = systems["blades in the dark"]
    rot_systems = [dnd, pf2, coc, blades]
    past_week_tables = build_past_week_session_tables(
        gm_ids,
        past_player_ids,
        occurrence_weeks_offset=-1,
        system_ids=rot_systems,
        title_index_offset=1,
    )
    two_weeks_ago_tables = build_past_week_session_tables(
        gm_ids,
        past_player_ids,
        occurrence_weeks_offset=-2,
        system_ids=rot_systems,
        title_index_offset=4,
    )
    upcoming_specs = build_hague_upcoming_specs(gm_ids, player_ids, systems)
    session_specs = [
        *upcoming_specs,
        *past_week_tables,
        *two_weeks_ago_tables,
    ]
    await _seed_org_nights(
        session,
        organization_id,
        venues=HAGUE_VENUE_SPECS,
        series_name=HAGUE_SERIES_NAME,
        weekday=3,
        session_specs=session_specs,
        adult_series_name=HAGUE_ADULT_SERIES_NAME,
        adult_weekday=5,
        adult_session_specs=build_hague_adult_series_specs(
            gm_ids, player_ids, systems
        ),
        gm_ids=gm_ids,
        org_admin_user_id=org_admin_user_id,
    )


async def seed_private_org_nights(
    session,
    organization_id: UUID,
    *,
    gm_ids: list[UUID],
    player_ids: list[UUID],
    past_player_ids: list[UUID],
    systems: dict[str, UUID],
    org_admin_user_id: UUID,
) -> None:
    """Private members' club: same fixture depth as public orgs (hidden from listings)."""
    dnd = systems["dungeons and dragons 5e"]
    coc = systems["call of cthulhu"]
    pf2 = systems["pathfinder 2e"]
    blades = systems["blades in the dark"]
    rot_systems = [dnd, pf2, coc, blades]
    past_week_tables = build_past_week_session_tables(
        gm_ids,
        past_player_ids,
        occurrence_weeks_offset=-1,
        system_ids=rot_systems,
        title_index_offset=2,
    )
    two_weeks_ago_tables = build_past_week_session_tables(
        gm_ids,
        past_player_ids,
        occurrence_weeks_offset=-2,
        system_ids=rot_systems,
        title_index_offset=5,
    )
    upcoming_specs = build_private_upcoming_specs(gm_ids, player_ids, systems)
    session_specs = [
        *upcoming_specs,
        *past_week_tables,
        *two_weeks_ago_tables,
    ]
    await _seed_org_nights(
        session,
        organization_id,
        venues=PRIVATE_VENUE_SPECS,
        series_name=PRIVATE_SERIES_NAME,
        weekday=0,
        session_specs=session_specs,
        adult_series_name=PRIVATE_ADULT_SERIES_NAME,
        adult_weekday=1,
        adult_session_specs=build_private_adult_series_specs(
            gm_ids, player_ids, systems
        ),
        gm_ids=gm_ids,
        org_admin_user_id=org_admin_user_id,
    )