"""Email send logging wrapper."""
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.email import ConsoleEmailBackend, EmailMessage, LoggingEmailBackend, get_email_backend
from app.domain.media.entity import EmailLog


@pytest.fixture
def email_log_session_factory(test_engine):
    factory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    with patch("app.services.email_log_service.AsyncSessionLocal", factory):
        yield factory


@pytest.mark.asyncio
async def test_logging_backend_records_accepted(
    db_session: AsyncSession, email_log_session_factory
):
    inner = AsyncMock(spec=ConsoleEmailBackend)
    inner.send = AsyncMock(return_value=True)
    backend = LoggingEmailBackend(inner, "console")
    msg = EmailMessage(
        to_email="user@example.com",
        to_name="User",
        subject="Hello",
        body_html="<p>secret</p>",
        body_text="secret",
    )
    assert await backend.send(msg) is True
    await db_session.commit()
    rows = (await db_session.execute(select(EmailLog))).scalars().all()
    assert len(rows) == 1
    row = rows[0]
    assert row.to_email == "user@example.com"
    assert row.to_name == "User"
    assert row.subject == "Hello"
    assert row.status == "accepted"
    assert row.backend == "console"
    assert row.error_message is None


@pytest.mark.asyncio
async def test_logging_backend_records_failed(
    db_session: AsyncSession, email_log_session_factory
):
    inner = AsyncMock(spec=ConsoleEmailBackend)
    inner.send = AsyncMock(return_value=False)
    backend = LoggingEmailBackend(inner, "smtp")
    msg = EmailMessage(
        to_email="fail@example.com",
        to_name=None,
        subject="Oops",
        body_html="<p>x</p>",
    )
    assert await backend.send(msg) is False
    await db_session.commit()
    rows = (await db_session.execute(select(EmailLog))).scalars().all()
    assert len(rows) == 1
    assert rows[0].status == "failed"
    assert rows[0].backend == "smtp"


@pytest.mark.asyncio
async def test_logging_backend_send_succeeds_when_persist_fails():
    inner = AsyncMock(spec=ConsoleEmailBackend)
    inner.send = AsyncMock(return_value=True)
    backend = LoggingEmailBackend(inner, "console")
    msg = EmailMessage(
        to_email="user@example.com",
        to_name=None,
        subject="Hi",
        body_html="<p>x</p>",
    )
    with patch(
        "app.services.email_log_service.record_email_send_attempt",
        new_callable=AsyncMock,
        side_effect=RuntimeError("db down"),
    ):
        assert await backend.send(msg) is True


def test_get_email_backend_wraps_with_logging():
    with patch("app.core.email.settings") as mock_settings:
        mock_settings.EMAIL_BACKEND = "console"
        backend = get_email_backend()
    assert isinstance(backend, LoggingEmailBackend)