"""GM credits API and end-of-night award integration."""
from datetime import timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.gm_credit.entity import (
    GmCreditLedgerEntry,
    GmCreditRedemption,
    GmCreditRedemptionStatus,
    GmCreditStore,
)
from app.domain.night.schemas import NightTableCreate
from app.domain.organization.entity import Organization
from app.domain.shared.entity import NightTableStatus
from app.domain.user.entity import User
from app.domain.night.entity import NightOccurrence
from app.services.night.gm_credit_sweep import award_due_session_credits
from app.services.night_service import NightService
from tests.api.v1.test_night import _as_gm


async def _award_after_night_end(db_session: AsyncSession, occurrence_id: str) -> None:
    occ = await db_session.get(NightOccurrence, UUID(occurrence_id))
    occ.ends_at = occ.ends_at - timedelta(days=14)
    await db_session.commit()
    await award_due_session_credits(db_session)


@pytest.mark.asyncio
async def test_end_of_night_awards_ledger_when_org_enabled(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
    admin_client: AsyncClient,
):
    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="Blades",
            title="Ledger Award",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    resp = await admin_client.post(
        f"/api/v1/nights/admin/tables/{table.id}/close",
        json={"payments": []},
    )
    assert resp.status_code == 200
    await _award_after_night_end(db_session, night_stack["occurrence_id"])
    count = await db_session.execute(
        select(func.count(GmCreditLedgerEntry.id)).where(
            GmCreditLedgerEntry.user_id == UUID(test_user["id"]),
            GmCreditLedgerEntry.organization_id == UUID(night_stack["organization_id"]),
        )
    )
    assert count.scalar_one() == 1


@pytest.mark.asyncio
async def test_end_of_night_skips_award_when_org_disabled(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    admin_client: AsyncClient,
):
    org = await db_session.get(Organization, UUID(night_stack["organization_id"]))
    org.gm_credits_enabled = False
    await db_session.commit()

    service = NightService(db_session)
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    table = await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="Blades",
            title="No Award",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )
    resp = await admin_client.post(
        f"/api/v1/nights/admin/tables/{table.id}/close",
        json={"payments": []},
    )
    assert resp.status_code == 200
    await _award_after_night_end(db_session, night_stack["occurrence_id"])
    count = await db_session.execute(select(func.count(GmCreditLedgerEntry.id)))
    assert count.scalar_one() == 0


@pytest.mark.asyncio
async def test_my_credits_nav_visible_false_for_super_admin(
    db_session: AsyncSession,
    night_stack: dict,
    admin_client: AsyncClient,
):
    org_id = night_stack["organization_id"]
    org = await db_session.get(Organization, UUID(org_id))
    org.gm_credits_enabled = True
    await db_session.commit()
    resp = await admin_client.get(
        f"/api/v1/users/me/gm-credits/visible?organization_id={org_id}"
    )
    assert resp.status_code == 200
    assert resp.json() == {"visible": False}


@pytest.mark.asyncio
async def test_redemption_request_reduces_available_balance(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    client: AsyncClient,
):
    org_id = UUID(night_stack["organization_id"])
    await _as_gm(db_session, test_user["id"], str(org_id))
    store = GmCreditStore(organization_id=org_id, name="Shop")
    db_session.add(store)
    db_session.add(
        GmCreditLedgerEntry(
            organization_id=org_id,
            user_id=UUID(test_user["id"]),
            entry_type="EARNED",
            amount=5,
        )
    )
    await db_session.commit()
    headers = {"X-User-ID": test_user["id"]}
    overview = await client.get(
        f"/api/v1/users/me/gm-credits?organization_id={org_id}",
        headers=headers,
    )
    assert overview.status_code == 200
    assert overview.json()["balance"]["available"] == 5
    req = await client.post(
        f"/api/v1/users/me/gm-credits/redemptions?organization_id={org_id}",
        json={"store_id": str(store.id), "amount": 3},
        headers=headers,
    )
    assert req.status_code == 201
    overview2 = await client.get(
        f"/api/v1/users/me/gm-credits?organization_id={org_id}",
        headers=headers,
    )
    assert overview2.json()["balance"]["available"] == 2


@pytest.mark.asyncio
async def test_redemption_request_accept_complete(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    admin_client: AsyncClient,
    client: AsyncClient,
):
    org_id = night_stack["organization_id"]
    await _as_gm(db_session, test_user["id"], org_id)
    store = GmCreditStore(organization_id=UUID(org_id), name="Local game shop")
    db_session.add(store)
    db_session.add(
        GmCreditLedgerEntry(
            organization_id=UUID(org_id),
            user_id=UUID(test_user["id"]),
            entry_type="EARNED",
            amount=2,
        )
    )
    await db_session.commit()
    await db_session.refresh(store)

    gm_headers = {"X-User-ID": test_user["id"]}
    create = await client.post(
        f"/api/v1/users/me/gm-credits/redemptions?organization_id={org_id}",
        headers=gm_headers,
        json={"store_id": str(store.id), "amount": 1},
    )
    assert create.status_code == 200
    redemption_id = create.json()["id"]

    accept = await admin_client.post(
        f"/api/v1/organizations/{org_id}/gm-credit-redemptions/{redemption_id}/accept"
    )
    assert accept.status_code == 200
    assert accept.json()["status"] == GmCreditRedemptionStatus.ACCEPTED.value

    patch = await client.patch(
        f"/api/v1/users/me/gm-credits/redemptions/{redemption_id}",
        headers=gm_headers,
        json={"amount": 2},
    )
    assert patch.status_code == 409

    complete = await admin_client.post(
        f"/api/v1/organizations/{org_id}/gm-credit-redemptions/{redemption_id}/complete"
    )
    assert complete.status_code == 200
    assert complete.json()["status"] == GmCreditRedemptionStatus.COMPLETED.value


@pytest.mark.asyncio
async def test_redemption_cancel_restores_balance(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    client: AsyncClient,
):
    org_id = night_stack["organization_id"]
    await _as_gm(db_session, test_user["id"], org_id)
    store = GmCreditStore(organization_id=UUID(org_id), name="Shop")
    db_session.add(store)
    db_session.add(
        GmCreditLedgerEntry(
            organization_id=UUID(org_id),
            user_id=UUID(test_user["id"]),
            entry_type="EARNED",
            amount=3,
        )
    )
    await db_session.commit()
    await db_session.refresh(store)

    headers = {"X-User-ID": test_user["id"]}
    create = await client.post(
        f"/api/v1/users/me/gm-credits/redemptions?organization_id={org_id}",
        headers=headers,
        json={"store_id": str(store.id), "amount": 2},
    )
    assert create.status_code == 200
    redemption_id = create.json()["id"]

    overview = await client.get(
        f"/api/v1/users/me/gm-credits?organization_id={org_id}",
        headers=headers,
    )
    assert overview.json()["balance"]["available"] == 1

    cancel = await client.post(
        f"/api/v1/users/me/gm-credits/redemptions/{redemption_id}/cancel",
        headers=headers,
    )
    assert cancel.status_code == 200

    overview2 = await client.get(
        f"/api/v1/users/me/gm-credits?organization_id={org_id}",
        headers=headers,
    )
    assert overview2.json()["balance"]["available"] == 3


@pytest.mark.asyncio
async def test_admin_gm_credit_transactions_filters(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    admin_client: AsyncClient,
):
    org_id = night_stack["organization_id"]
    user = await db_session.get(User, UUID(test_user["id"]))
    db_session.add(
        GmCreditLedgerEntry(
            organization_id=UUID(org_id),
            user_id=UUID(test_user["id"]),
            entry_type="EARNED",
            amount=3,
        )
    )
    await db_session.commit()

    base = f"/api/v1/organizations/{org_id}/gm-credits/transactions"
    all_resp = await admin_client.get(base)
    assert all_resp.status_code == 200
    assert all_resp.json()["total"] >= 1

    email_part = user.email.split("@")[0]
    match = await admin_client.get(base, params={"q": email_part})
    assert match.status_code == 200
    assert match.json()["total"] >= 1

    wrong_amt = await admin_client.get(base, params={"amount": 99})
    assert wrong_amt.status_code == 200
    assert wrong_amt.json()["total"] == 0

    future = await admin_client.get(
        base, params={"date_from": "2099-01-01T00:00:00+00:00"}
    )
    assert future.status_code == 200
    assert future.json()["total"] == 0