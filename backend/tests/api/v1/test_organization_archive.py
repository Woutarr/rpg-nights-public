"""Archiving, restoring and permanently deleting organisations."""
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.gm_credit.entity import GmCreditRedemption, GmCreditStore
from app.domain.media.entity import AuditLog
from app.domain.messaging.entity import OrgMessageSchedule
from app.domain.night.entity import NightBooking, NightOccurrence, NightTable, Venue
from app.domain.organization.entity import Organization, OrganizationMembership
from app.domain.shared.entity import NightTableStatus
from app.domain.user.entity import User
from app.infrastructure.messaging_repository import MessagingRepository
from app.services.night.gm_credit_sweep import award_due_session_credits
from app.services.night_service import NightService
from app.services.organization import ARCHIVE_RETENTION_DAYS


@pytest.fixture
async def published_table(
    db_session: AsyncSession, night_stack: dict, test_organizer: dict
) -> dict:
    table = NightTable(
        id=uuid4(),
        occurrence_id=UUID(night_stack["occurrence_id"]),
        room_table_id=UUID(night_stack["room_table_id"]),
        created_by_user_id=UUID(test_organizer["id"]),
        title="Archive Me",
        max_players=4,
        status=NightTableStatus.PUBLISHED.value,
    )
    db_session.add(table)
    await db_session.commit()
    return {**night_stack, "table_id": str(table.id)}


def _as_user(user: dict) -> dict:
    return {"X-User-ID": user["id"]}


async def _archive(client: AsyncClient, superadmin: dict, org_id: str):
    return await client.post(
        f"/api/v1/organizations/{org_id}/archive", headers=_as_user(superadmin)
    )


async def _backdate_archive(
    db_session: AsyncSession, org_id: str, age: timedelta
) -> None:
    org = await db_session.get(Organization, UUID(org_id))
    org.archived_at = datetime.now(timezone.utc) - age
    await db_session.commit()


async def _purge(client: AsyncClient, superadmin: dict, org_id: str, slug: str):
    return await client.delete(
        f"/api/v1/organizations/{org_id}",
        params={"confirm_slug": slug},
        headers=_as_user(superadmin),
    )


async def _count(db_session: AsyncSession, model) -> int:
    return (await db_session.execute(select(func.count()).select_from(model))).scalar_one()


@pytest.mark.asyncio
async def test_archive_requires_super_admin(
    client: AsyncClient, test_organizer: dict, test_organization: dict
):
    resp = await client.post(
        f"/api/v1/organizations/{test_organization['id']}/archive",
        headers=_as_user(test_organizer),
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_archive_sets_utc_timestamp_and_audits(
    client: AsyncClient,
    db_session: AsyncSession,
    test_super_admin: dict,
    test_organization: dict,
):
    resp = await _archive(client, test_super_admin, test_organization["id"])

    assert resp.status_code == 200
    archived_at = datetime.fromisoformat(resp.json()["archived_at"])
    assert archived_at.utcoffset() == timedelta(0)
    unlocks_at = datetime.fromisoformat(resp.json()["purge_available_at"])
    assert unlocks_at - archived_at == timedelta(days=90)
    actions = (await db_session.execute(select(AuditLog.action))).scalars().all()
    assert "ARCHIVE" in actions


@pytest.mark.asyncio
async def test_archive_twice_is_rejected(
    client: AsyncClient, test_super_admin: dict, test_organization: dict
):
    await _archive(client, test_super_admin, test_organization["id"])

    resp = await _archive(client, test_super_admin, test_organization["id"])

    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_admin_list_includes_archived_only_on_request(
    client: AsyncClient, test_super_admin: dict, test_organization: dict
):
    await _archive(client, test_super_admin, test_organization["id"])

    default = await client.get(
        "/api/v1/organizations/", headers=_as_user(test_super_admin)
    )
    everything = await client.get(
        "/api/v1/organizations/",
        params={"include_archived": "true"},
        headers=_as_user(test_super_admin),
    )

    assert default.json() == []
    assert [o["id"] for o in everything.json()] == [test_organization["id"]]


@pytest.mark.asyncio
async def test_archived_org_is_hidden_from_public_and_members(
    client: AsyncClient,
    test_super_admin: dict,
    test_organizer: dict,
    test_user: dict,
    published_table: dict,
):
    org_id = published_table["organization_id"]
    await _archive(client, test_super_admin, org_id)
    member = _as_user(test_organizer)

    assert (await client.get("/api/v1/organizations/public")).json() == []
    assert (await client.get("/api/v1/organizations/home-preview")).json() == []
    assert (await client.get("/api/v1/organizations/by-slug/test-org")).status_code == 404
    join = await client.post(
        "/api/v1/organizations/by-slug/test-org/join", headers=_as_user(test_user)
    )
    assert join.status_code == 404
    assert (
        await client.get(f"/api/v1/organizations/{org_id}", headers=member)
    ).status_code == 404
    memberships = await client.get(
        "/api/v1/users/me/organization-memberships", headers=member
    )
    assert memberships.json() == []
    members = await client.get(
        f"/api/v1/organizations/{org_id}/members", headers=member
    )
    assert members.status_code == 403


@pytest.mark.asyncio
async def test_archived_org_tables_cannot_be_opened_or_booked(
    client: AsyncClient,
    db_session: AsyncSession,
    test_super_admin: dict,
    test_user: dict,
    published_table: dict,
):
    await _archive(client, test_super_admin, published_table["organization_id"])
    table_id = published_table["table_id"]

    detail = await client.get(
        f"/api/v1/nights/tables/{table_id}", headers=_as_user(test_user)
    )
    booking = await client.post(
        f"/api/v1/nights/tables/{table_id}/bookings", headers=_as_user(test_user)
    )

    assert detail.status_code == 404
    assert booking.status_code == 404
    assert await _count(db_session, NightBooking) == 0


@pytest.mark.asyncio
async def test_archived_org_leaves_my_bookings_and_admin_sessions(
    client: AsyncClient,
    test_super_admin: dict,
    test_user: dict,
    published_table: dict,
):
    booked = await client.post(
        f"/api/v1/nights/tables/{published_table['table_id']}/bookings",
        headers=_as_user(test_user),
    )
    assert booked.status_code in (200, 201)
    await _archive(client, test_super_admin, published_table["organization_id"])

    mine = await client.get("/api/v1/nights/my-bookings", headers=_as_user(test_user))
    sessions = await client.get(
        "/api/v1/nights/admin/tables", headers=_as_user(test_super_admin)
    )
    history = await client.get(
        "/api/v1/nights/admin/history", headers=_as_user(test_super_admin)
    )

    assert mine.json() == []
    assert sessions.json()["total"] == 0
    assert history.json()["total"] == 0


@pytest.mark.asyncio
async def test_restore_brings_the_organisation_back(
    client: AsyncClient,
    test_super_admin: dict,
    test_organizer: dict,
    published_table: dict,
):
    org_id = published_table["organization_id"]
    await _archive(client, test_super_admin, org_id)

    resp = await client.post(
        f"/api/v1/organizations/{org_id}/restore",
        headers=_as_user(test_super_admin),
    )

    assert resp.status_code == 200
    assert resp.json()["archived_at"] is None
    assert (await client.get("/api/v1/organizations/by-slug/test-org")).status_code == 200
    detail = await client.get(
        f"/api/v1/nights/tables/{published_table['table_id']}",
        headers=_as_user(test_organizer),
    )
    assert detail.status_code == 200


@pytest.mark.asyncio
async def test_purge_is_rejected_for_active_org(
    client: AsyncClient, test_super_admin: dict, test_organization: dict
):
    resp = await _purge(
        client, test_super_admin, test_organization["id"], "test-org"
    )
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_purge_is_rejected_just_before_retention_ends(
    client: AsyncClient,
    db_session: AsyncSession,
    test_super_admin: dict,
    test_organization: dict,
):
    await _backdate_archive(
        db_session,
        test_organization["id"],
        timedelta(days=ARCHIVE_RETENTION_DAYS) - timedelta(minutes=5),
    )

    resp = await _purge(
        client, test_super_admin, test_organization["id"], "test-org"
    )

    assert ARCHIVE_RETENTION_DAYS == 90
    assert resp.status_code == 409
    assert await _count(db_session, Organization) == 1


@pytest.mark.asyncio
async def test_purge_is_rejected_on_wrong_slug(
    client: AsyncClient,
    db_session: AsyncSession,
    test_super_admin: dict,
    test_organization: dict,
):
    await _backdate_archive(db_session, test_organization["id"], timedelta(days=91))

    resp = await _purge(client, test_super_admin, test_organization["id"], "other")

    assert resp.status_code == 400
    assert await _count(db_session, Organization) == 1


@pytest.mark.asyncio
async def test_purge_requires_super_admin(
    client: AsyncClient,
    db_session: AsyncSession,
    test_organizer: dict,
    test_organization: dict,
):
    await _backdate_archive(db_session, test_organization["id"], timedelta(days=91))

    resp = await _purge(client, test_organizer, test_organization["id"], "test-org")

    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_purge_removes_populated_org_and_keeps_users(
    client: AsyncClient,
    db_session: AsyncSession,
    test_super_admin: dict,
    test_organizer: dict,
    test_user: dict,
    published_table: dict,
):
    org_id = UUID(published_table["organization_id"])
    store = GmCreditStore(id=uuid4(), organization_id=org_id, name="Shop")
    db_session.add(store)
    await db_session.flush()
    db_session.add_all(
        [
            GmCreditRedemption(
                organization_id=org_id,
                user_id=UUID(test_organizer["id"]),
                store_id=store.id,
                amount=1,
                status="REQUESTED",
            ),
            NightBooking(
                night_table_id=UUID(published_table["table_id"]),
                user_id=UUID(test_user["id"]),
            ),
        ]
    )
    await db_session.commit()
    await _backdate_archive(db_session, str(org_id), timedelta(days=91))
    users_before = await _count(db_session, User)

    resp = await _purge(client, test_super_admin, str(org_id), "test-org")

    assert resp.status_code == 204
    for model in (
        Organization,
        OrganizationMembership,
        Venue,
        NightOccurrence,
        NightTable,
        NightBooking,
        GmCreditStore,
        GmCreditRedemption,
    ):
        assert await _count(db_session, model) == 0, model.__name__
    assert await _count(db_session, User) == users_before
    actions = (await db_session.execute(select(AuditLog.action))).scalars().all()
    assert "PURGE" in actions


@pytest.mark.asyncio
async def test_archived_org_schedules_are_not_run(
    client: AsyncClient,
    db_session: AsyncSession,
    test_super_admin: dict,
    test_organization: dict,
):
    db_session.add(
        OrgMessageSchedule(
            organization_id=UUID(test_organization["id"]),
            message_type="OPEN_SEAT_DIGEST",
            enabled=True,
        )
    )
    await db_session.commit()
    repo = MessagingRepository(db_session)
    assert len(await repo.list_all_enabled_schedules()) == 1

    await _archive(client, test_super_admin, test_organization["id"])

    assert await repo.list_all_enabled_schedules() == []


@pytest.mark.asyncio
async def test_archived_org_credits_wait_for_restore(
    client: AsyncClient,
    db_session: AsyncSession,
    test_super_admin: dict,
    published_table: dict,
):
    occ = await db_session.get(
        NightOccurrence, UUID(published_table["occurrence_id"])
    )
    occ.ends_at = datetime.now(timezone.utc) - timedelta(days=1)
    await db_session.commit()
    org_id = published_table["organization_id"]
    await _archive(client, test_super_admin, org_id)

    assert await award_due_session_credits(db_session) == 0

    await client.post(
        f"/api/v1/organizations/{org_id}/restore",
        headers=_as_user(test_super_admin),
    )
    assert await award_due_session_credits(db_session) == 1


@pytest.mark.asyncio
async def test_bookings_in_archived_org_do_not_block_other_nights(
    client: AsyncClient,
    db_session: AsyncSession,
    test_super_admin: dict,
    test_user: dict,
    published_table: dict,
):
    booked = await client.post(
        f"/api/v1/nights/tables/{published_table['table_id']}/bookings",
        headers=_as_user(test_user),
    )
    assert booked.status_code in (200, 201)
    service = NightService(db_session)
    start = published_table["occurrence_start"]
    user_id = UUID(test_user["id"])
    window = (start, start + timedelta(hours=4))
    assert await service._player_time_overlap(user_id, *window)

    await _archive(client, test_super_admin, published_table["organization_id"])

    assert not await service._player_time_overlap(user_id, *window)
