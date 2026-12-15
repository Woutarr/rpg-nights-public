"""Hourly session discussion digest emails."""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.domain.night.entity import (
    SessionDiscussionCursor,
    SessionDiscussionMute,
    SessionDiscussionPost,
)
from app.domain.night.schemas import (
    NightTableCreate,
    SessionDiscussionMuteUpdate,
    SessionDiscussionPostCreate,
)
from app.domain.organization.entity import Organization
from app.domain.user.entity import User
from app.services.night.discussion_digest_sweep import (
    DISCUSSION_DIGEST_HOUR_END,
    DISCUSSION_DIGEST_HOUR_START,
    _record_digest_sent,
    mark_discussion_seen,
    run_discussion_digest_for_org,
    run_discussion_digest_sweeps,
)
from app.services.night.discussion_service import SessionDiscussionService
from app.services.night_service import NightService
from tests.api.v1.test_night import _as_gm


async def _add_post(
    db_session: AsyncSession,
    table_id: UUID,
    author_id: UUID,
    body: str,
    created_at: datetime,
) -> None:
    post = SessionDiscussionPost(
        night_table_id=table_id,
        author_user_id=author_id,
        body=body,
    )
    db_session.add(post)
    await db_session.flush()
    post.created_at = created_at
    post.updated_at = created_at
    await db_session.commit()


async def _published_table(db_session: AsyncSession, night_stack: dict, gm: User):
    service = NightService(db_session)
    start = night_stack["occurrence_start"]
    now_utc = (start - timedelta(days=1)).astimezone(ZoneInfo("UTC"))
    return await service.suggest_table(
        NightTableCreate(
            occurrence_id=UUID(night_stack["occurrence_id"]),
            room_table_id=UUID(night_stack["room_table_id"]),
            game_system_name="Talk",
            title="Chat Table",
            language="en",
            max_players=4,
            publish=True,
        ),
        gm,
        now_utc=now_utc,
    )


@pytest.mark.asyncio
async def test_create_post_does_not_send_immediate_email(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
):
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    gm_user = await db_session.get(User, UUID(test_user["id"]))
    table = await _published_table(db_session, night_stack, gm_user)
    await NightService(db_session).book_table(
        table.id, await db_session.get(User, UUID(second_test_user["id"]))
    )
    await db_session.commit()

    discussion = SessionDiscussionService(db_session)
    with patch("app.core.email.get_email_backend") as backend_factory:
        backend_factory.return_value.send = AsyncMock()
        await discussion.create_post(
            table,
            gm_user,
            SessionDiscussionPostCreate(body="Hello party"),
        )
        await db_session.commit()
        backend_factory.return_value.send.assert_not_called()


@pytest.mark.asyncio
async def test_digest_notifies_player_not_author(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
):
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    gm_user = await db_session.get(User, UUID(test_user["id"]))
    player = await db_session.get(User, UUID(second_test_user["id"]))
    table = await _published_table(db_session, night_stack, gm_user)
    await NightService(db_session).book_table(table.id, player)
    await db_session.commit()

    post_at = datetime(2026, 6, 15, 7, 0, tzinfo=ZoneInfo("Europe/Amsterdam")).astimezone(
        ZoneInfo("UTC")
    )
    await _add_post(db_session, table.id, gm_user.id, "GM note", post_at)

    run_at = datetime(2026, 6, 15, 8, 15, tzinfo=ZoneInfo("Europe/Amsterdam")).astimezone(
        ZoneInfo("UTC")
    )
    with patch(
        "app.services.night.discussion_digest_sweep.get_email_backend"
    ) as backend_factory:
        send = AsyncMock(return_value=True)
        backend_factory.return_value.send = send
        with patch("app.core.config.settings.EMAIL_ENABLED", True):
            sent = await run_discussion_digest_for_org(
                db_session,
                UUID(night_stack["organization_id"]),
                run_at,
                force=True,
            )
    assert sent == 1
    send.assert_awaited_once()
    msg = send.await_args[0][0]
    assert msg.to_email == player.email


@pytest.mark.asyncio
async def test_opening_thread_before_digest_suppresses_mail(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
):
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    gm_user = await db_session.get(User, UUID(test_user["id"]))
    player = await db_session.get(User, UUID(second_test_user["id"]))
    table = await _published_table(db_session, night_stack, gm_user)
    await NightService(db_session).book_table(table.id, player)
    await db_session.commit()

    post_at = datetime(2026, 6, 15, 8, 0, tzinfo=ZoneInfo("Europe/Amsterdam")).astimezone(
        ZoneInfo("UTC")
    )
    await _add_post(db_session, table.id, gm_user.id, "Before open", post_at)
    discussion = SessionDiscussionService(db_session)
    await discussion.get_thread(table, player)
    await db_session.commit()

    run_at = datetime(2026, 6, 15, 9, 5, tzinfo=ZoneInfo("Europe/Amsterdam")).astimezone(
        ZoneInfo("UTC")
    )
    with patch(
        "app.services.night.discussion_digest_sweep.get_email_backend"
    ) as backend_factory:
        send = AsyncMock(return_value=True)
        backend_factory.return_value.send = send
        with patch("app.core.config.settings.EMAIL_ENABLED", True):
            sent = await run_discussion_digest_for_org(
                db_session,
                UUID(night_stack["organization_id"]),
                run_at,
                force=True,
            )
    assert sent == 0
    send.assert_not_awaited()


@pytest.mark.asyncio
async def test_same_hour_sweep_runs_once(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
):
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    gm_user = await db_session.get(User, UUID(test_user["id"]))
    player = await db_session.get(User, UUID(second_test_user["id"]))
    table = await _published_table(db_session, night_stack, gm_user)
    await NightService(db_session).book_table(table.id, player)
    await db_session.commit()

    post_at = datetime(2026, 6, 15, 9, 30, tzinfo=ZoneInfo("Europe/Amsterdam")).astimezone(
        ZoneInfo("UTC")
    )
    await _add_post(db_session, table.id, gm_user.id, "Once", post_at)

    run_at = datetime(2026, 6, 15, 10, 5, tzinfo=ZoneInfo("Europe/Amsterdam")).astimezone(
        ZoneInfo("UTC")
    )
    with patch(
        "app.services.night.discussion_digest_sweep.get_email_backend"
    ) as backend_factory:
        send = AsyncMock(return_value=True)
        backend_factory.return_value.send = send
        with patch("app.core.config.settings.EMAIL_ENABLED", True):
            first = await run_discussion_digest_for_org(
                db_session,
                UUID(night_stack["organization_id"]),
                run_at,
                force=False,
            )
            second = await run_discussion_digest_for_org(
                db_session,
                UUID(night_stack["organization_id"]),
                run_at,
                force=False,
            )
    assert first == 1
    assert second == 0
    assert send.await_count == 1


@pytest.mark.asyncio
async def test_next_hour_sends_only_new_unseen_posts(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
):
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    gm_user = await db_session.get(User, UUID(test_user["id"]))
    player = await db_session.get(User, UUID(second_test_user["id"]))
    table = await _published_table(db_session, night_stack, gm_user)
    await NightService(db_session).book_table(table.id, player)
    await db_session.commit()

    hour_one = datetime(2026, 6, 15, 11, 5, tzinfo=ZoneInfo("Europe/Amsterdam")).astimezone(
        ZoneInfo("UTC")
    )
    hour_two = hour_one + timedelta(hours=1)
    await _add_post(
        db_session,
        table.id,
        gm_user.id,
        "Hour one",
        hour_one - timedelta(minutes=30),
    )

    with patch(
        "app.services.night.discussion_digest_sweep.get_email_backend"
    ) as backend_factory:
        send = AsyncMock(return_value=True)
        backend_factory.return_value.send = send
        with patch("app.core.config.settings.EMAIL_ENABLED", True):
            assert (
                await run_discussion_digest_for_org(
                    db_session,
                    UUID(night_stack["organization_id"]),
                    hour_one,
                    force=False,
                )
                == 1
            )
            assert (
                await run_discussion_digest_for_org(
                    db_session,
                    UUID(night_stack["organization_id"]),
                    hour_two,
                    force=False,
                )
                == 0
            )
            await _add_post(
                db_session,
                table.id,
                gm_user.id,
                "Hour two",
                hour_two - timedelta(minutes=10),
            )
            assert (
                await run_discussion_digest_for_org(
                    db_session,
                    UUID(night_stack["organization_id"]),
                    hour_two + timedelta(minutes=1),
                    force=False,
                )
                == 0
            )
            hour_three = hour_two + timedelta(hours=1)
            assert (
                await run_discussion_digest_for_org(
                    db_session,
                    UUID(night_stack["organization_id"]),
                    hour_three,
                    force=False,
                )
                == 0
            )
    assert send.await_count == 1


@pytest.mark.asyncio
async def test_second_mail_only_after_user_opens_thread(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
):
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    gm_user = await db_session.get(User, UUID(test_user["id"]))
    player = await db_session.get(User, UUID(second_test_user["id"]))
    table = await _published_table(db_session, night_stack, gm_user)
    await NightService(db_session).book_table(table.id, player)
    await db_session.commit()

    hour_one = datetime(2026, 6, 15, 11, 5, tzinfo=ZoneInfo("Europe/Amsterdam")).astimezone(
        ZoneInfo("UTC")
    )
    hour_two = hour_one + timedelta(hours=1)
    hour_three = hour_two + timedelta(hours=1)
    await _add_post(
        db_session,
        table.id,
        gm_user.id,
        "First batch",
        hour_one - timedelta(minutes=30),
    )

    with patch(
        "app.services.night.discussion_digest_sweep.get_email_backend"
    ) as backend_factory:
        send = AsyncMock(return_value=True)
        backend_factory.return_value.send = send
        with patch("app.core.config.settings.EMAIL_ENABLED", True):
            assert (
                await run_discussion_digest_for_org(
                    db_session,
                    UUID(night_stack["organization_id"]),
                    hour_one,
                    force=False,
                )
                == 1
            )
            await _add_post(
                db_session,
                table.id,
                gm_user.id,
                "While away",
                hour_two - timedelta(minutes=20),
            )
            assert (
                await run_discussion_digest_for_org(
                    db_session,
                    UUID(night_stack["organization_id"]),
                    hour_two,
                    force=False,
                )
                == 0
            )
            await mark_discussion_seen(db_session, table.id, player.id, now=hour_two)
            await db_session.commit()
            await _add_post(
                db_session,
                table.id,
                gm_user.id,
                "After they looked",
                hour_three - timedelta(minutes=15),
            )
            assert (
                await run_discussion_digest_for_org(
                    db_session,
                    UUID(night_stack["organization_id"]),
                    hour_three,
                    force=False,
                )
                == 1
            )
    assert send.await_count == 2


@pytest.mark.asyncio
async def test_quiet_hours_window(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
):
    org = await db_session.get(Organization, UUID(night_stack["organization_id"]))
    org.timezone = "UTC"
    await db_session.commit()

    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    gm_user = await db_session.get(User, UUID(test_user["id"]))
    player = await db_session.get(User, UUID(second_test_user["id"]))
    table = await _published_table(db_session, night_stack, gm_user)
    await NightService(db_session).book_table(table.id, player)
    await db_session.commit()

    overnight = datetime(2026, 6, 15, 2, 0, tzinfo=ZoneInfo("UTC"))
    await _add_post(db_session, table.id, gm_user.id, "Overnight", overnight)

    with patch(
        "app.services.night.discussion_digest_sweep.get_email_backend"
    ) as backend_factory:
        send = AsyncMock(return_value=True)
        backend_factory.return_value.send = send
        with patch("app.core.config.settings.EMAIL_ENABLED", True):
            assert (
                await run_discussion_digest_sweeps(
                    db_session, datetime(2026, 6, 15, 7, 30, tzinfo=ZoneInfo("UTC"))
                )
                == 0
            )
            assert (
                await run_discussion_digest_sweeps(
                    db_session, datetime(2026, 6, 15, 8, 30, tzinfo=ZoneInfo("UTC"))
                )
                == 1
            )
            at_22 = datetime(2026, 6, 15, 22, 15, tzinfo=ZoneInfo("UTC"))
            assert (
                await run_discussion_digest_for_org(
                    db_session, org.id, at_22, force=False
                )
                == 0
            )
            assert (
                await run_discussion_digest_sweeps(
                    db_session, datetime(2026, 6, 15, 23, 30, tzinfo=ZoneInfo("UTC"))
                )
                == 0
            )
    assert send.await_count == 1


@pytest.mark.asyncio
async def test_muted_user_skips_digest(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
):
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    gm_user = await db_session.get(User, UUID(test_user["id"]))
    player = await db_session.get(User, UUID(second_test_user["id"]))
    table = await _published_table(db_session, night_stack, gm_user)
    await NightService(db_session).book_table(table.id, player)
    db_session.add(
        SessionDiscussionMute(
            night_table_id=table.id,
            user_id=player.id,
            emails_enabled=False,
        )
    )
    await db_session.commit()

    await SessionDiscussionService(db_session).create_post(
        table,
        gm_user,
        SessionDiscussionPostCreate(body="Muted"),
    )
    await db_session.commit()

    run_at = datetime(2026, 6, 15, 12, 10, tzinfo=ZoneInfo("Europe/Amsterdam")).astimezone(
        ZoneInfo("UTC")
    )
    with patch(
        "app.services.night.discussion_digest_sweep.get_email_backend"
    ) as backend_factory:
        send = AsyncMock(return_value=True)
        backend_factory.return_value.send = send
        with patch("app.core.config.settings.EMAIL_ENABLED", True):
            sent = await run_discussion_digest_for_org(
                db_session,
                UUID(night_stack["organization_id"]),
                run_at,
                force=True,
            )
    assert sent == 0
    send.assert_not_awaited()


@pytest.mark.asyncio
async def test_discussion_default_off_skips_digest(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
):
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    gm_user = await db_session.get(User, UUID(test_user["id"]))
    player = await db_session.get(User, UUID(second_test_user["id"]))
    player.discussion_email_default = False
    player.email_notifications = True
    await db_session.flush()
    table = await _published_table(db_session, night_stack, gm_user)
    await NightService(db_session).book_table(table.id, player)
    await db_session.commit()

    await SessionDiscussionService(db_session).create_post(
        table,
        gm_user,
        SessionDiscussionPostCreate(body="No mail"),
    )
    await db_session.commit()

    run_at = datetime(2026, 6, 15, 13, 10, tzinfo=ZoneInfo("Europe/Amsterdam")).astimezone(
        ZoneInfo("UTC")
    )
    with patch(
        "app.services.night.discussion_digest_sweep.get_email_backend"
    ) as backend_factory:
        send = AsyncMock(return_value=True)
        backend_factory.return_value.send = send
        with patch("app.core.config.settings.EMAIL_ENABLED", True):
            sent = await run_discussion_digest_for_org(
                db_session,
                UUID(night_stack["organization_id"]),
                run_at,
                force=True,
            )
    assert sent == 0
    send.assert_not_awaited()


@pytest.mark.asyncio
async def test_explicit_follow_when_default_off_sends_digest(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
):
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    gm_user = await db_session.get(User, UUID(test_user["id"]))
    player = await db_session.get(User, UUID(second_test_user["id"]))
    player.discussion_email_default = False
    await db_session.flush()
    table = await _published_table(db_session, night_stack, gm_user)
    await NightService(db_session).book_table(table.id, player)
    db_session.add(
        SessionDiscussionMute(
            night_table_id=table.id,
            user_id=player.id,
            emails_enabled=True,
        )
    )
    await db_session.commit()

    post_at = datetime(2026, 6, 15, 14, 0, tzinfo=ZoneInfo("Europe/Amsterdam")).astimezone(
        ZoneInfo("UTC")
    )
    await _add_post(db_session, table.id, gm_user.id, "Follow me", post_at)

    run_at = datetime(2026, 6, 15, 15, 5, tzinfo=ZoneInfo("Europe/Amsterdam")).astimezone(
        ZoneInfo("UTC")
    )
    with patch(
        "app.services.night.discussion_digest_sweep.get_email_backend"
    ) as backend_factory:
        send = AsyncMock(return_value=True)
        backend_factory.return_value.send = send
        with patch("app.core.config.settings.EMAIL_ENABLED", True):
            sent = await run_discussion_digest_for_org(
                db_session,
                UUID(night_stack["organization_id"]),
                run_at,
                force=True,
            )
    assert sent == 1
    send.assert_awaited_once()


@pytest.mark.asyncio
async def test_mute_toggle_back_to_default_removes_override_row(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
):
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    gm_user = await db_session.get(User, UUID(test_user["id"]))
    player = await db_session.get(User, UUID(second_test_user["id"]))
    table = await _published_table(db_session, night_stack, gm_user)
    await NightService(db_session).book_table(table.id, player)
    await db_session.commit()

    discussion = SessionDiscussionService(db_session)
    await discussion.set_mute(
        table, player, SessionDiscussionMuteUpdate(muted=True)
    )
    await db_session.commit()
    row = await db_session.execute(
        select(SessionDiscussionMute).where(
            SessionDiscussionMute.night_table_id == table.id,
            SessionDiscussionMute.user_id == player.id,
        )
    )
    assert row.scalar_one_or_none() is not None

    await discussion.set_mute(
        table, player, SessionDiscussionMuteUpdate(muted=False)
    )
    await db_session.commit()
    row = await db_session.execute(
        select(SessionDiscussionMute).where(
            SessionDiscussionMute.night_table_id == table.id,
            SessionDiscussionMute.user_id == player.id,
        )
    )
    assert row.scalar_one_or_none() is None


@pytest.mark.asyncio
async def test_concurrent_mark_discussion_seen_one_cursor(
    test_engine,
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
):
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    gm_user = await db_session.get(User, UUID(test_user["id"]))
    table = await _published_table(db_session, night_stack, gm_user)
    await db_session.commit()

    session_factory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async def mark_seen() -> None:
        async with session_factory() as session:
            await mark_discussion_seen(session, table.id, gm_user.id)
            await session.commit()

    await asyncio.gather(mark_seen(), mark_seen())

    result = await db_session.execute(
        select(SessionDiscussionCursor).where(
            SessionDiscussionCursor.night_table_id == table.id,
            SessionDiscussionCursor.user_id == gm_user.id,
        )
    )
    rows = list(result.scalars().all())
    assert len(rows) == 1
    seen = rows[0].last_seen_at
    assert seen is not None
    if seen.tzinfo is None:
        seen = seen.replace(tzinfo=timezone.utc)
    assert seen > datetime(2020, 1, 1, tzinfo=timezone.utc)


@pytest.mark.asyncio
async def test_concurrent_seen_and_digest_record_preserves_both_fields(
    test_engine,
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
):
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    gm_user = await db_session.get(User, UUID(test_user["id"]))
    table = await _published_table(db_session, night_stack, gm_user)
    await db_session.commit()

    notified_at = datetime(2026, 6, 15, 11, 0, tzinfo=timezone.utc)
    session_factory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async def record_digest() -> None:
        async with session_factory() as session:
            await _record_digest_sent(session, table.id, gm_user.id, notified_at)
            await session.commit()

    async def mark_seen() -> None:
        async with session_factory() as session:
            await mark_discussion_seen(session, table.id, gm_user.id)
            await session.commit()

    await asyncio.gather(record_digest(), mark_seen())

    async with session_factory() as read_session:
        result = await read_session.execute(
            select(SessionDiscussionCursor).where(
                SessionDiscussionCursor.night_table_id == table.id,
                SessionDiscussionCursor.user_id == gm_user.id,
            )
        )
        row = result.scalar_one()
    assert row.last_notified_at == notified_at
    assert row.last_seen_at is not None
    epoch = datetime(1970, 1, 1, tzinfo=timezone.utc)
    seen = row.last_seen_at
    if seen.tzinfo is None:
        seen = seen.replace(tzinfo=timezone.utc)
    assert seen > epoch


@pytest.mark.asyncio
async def test_create_post_persists_updated_at(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
):
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    gm_user = await db_session.get(User, UUID(test_user["id"]))
    table = await _published_table(db_session, night_stack, gm_user)
    discussion = SessionDiscussionService(db_session)
    post = await discussion.create_post(
        table,
        gm_user,
        SessionDiscussionPostCreate(body="Persist timestamps"),
    )
    await db_session.flush()
    row = await db_session.get(SessionDiscussionPost, post.id)
    assert row is not None
    assert row.updated_at is not None


@pytest.mark.asyncio
async def test_mute_opt_out_persists_updated_at(
    db_session: AsyncSession,
    night_stack: dict,
    test_user: dict,
    second_test_user: dict,
):
    gm = await _as_gm(db_session, test_user["id"], night_stack["organization_id"])
    gm_user = await db_session.get(User, UUID(test_user["id"]))
    player = await db_session.get(User, UUID(second_test_user["id"]))
    assert player.discussion_email_default is True
    table = await _published_table(db_session, night_stack, gm_user)
    await NightService(db_session).book_table(table.id, player)
    await db_session.commit()

    discussion = SessionDiscussionService(db_session)
    await discussion.set_mute(
        table, player, SessionDiscussionMuteUpdate(muted=True)
    )
    await db_session.flush()
    result = await db_session.execute(
        select(SessionDiscussionMute).where(
            SessionDiscussionMute.night_table_id == table.id,
            SessionDiscussionMute.user_id == player.id,
        )
    )
    mute = result.scalar_one()
    assert mute.emails_enabled is False
    assert mute.updated_at is not None


def test_digest_window_constants():
    assert DISCUSSION_DIGEST_HOUR_START == 8
    assert DISCUSSION_DIGEST_HOUR_END == 22