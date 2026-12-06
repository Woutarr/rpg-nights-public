"""Outbound email attempt logging and admin reads."""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Optional

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.domain.media.entity import EmailLog

logger = logging.getLogger(__name__)

ERROR_MESSAGE_MAX_LEN = 500


async def record_email_send_attempt(
    *,
    to_email: str,
    to_name: Optional[str],
    subject: str,
    status: str,
    backend: str,
    error_message: Optional[str] = None,
) -> None:
    """Persist a send attempt in its own session so request rollbacks cannot undo it."""
    truncated_error = None
    if error_message:
        truncated_error = error_message[:ERROR_MESSAGE_MAX_LEN]

    try:
        async with AsyncSessionLocal() as session:
            session.add(
                EmailLog(
                    to_email=to_email,
                    to_name=to_name,
                    subject=subject,
                    status=status,
                    backend=backend,
                    error_message=truncated_error,
                )
            )
            await session.commit()
    except Exception as exc:
        logger.error("Failed to persist email log for %s: %s", to_email, exc)


class EmailLogService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    def _order(self, sort: str):
        descending = sort.startswith("-")
        key = sort[1:] if descending else sort
        col = EmailLog.created_at
        if key == "to_email":
            col = EmailLog.to_email
        elif key == "subject":
            col = EmailLog.subject
        elif key == "status":
            col = EmailLog.status
        elif key == "backend":
            col = EmailLog.backend
        return col.desc() if descending else col.asc()

    def _filters(
        self,
        *,
        q: Optional[str] = None,
        status: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
    ) -> list:
        filters: list = []
        if q:
            pattern = f"%{q.strip()}%"
            filters.append(
                or_(
                    EmailLog.to_email.ilike(pattern),
                    EmailLog.subject.ilike(pattern),
                    EmailLog.to_name.ilike(pattern),
                )
            )
        if status:
            filters.append(EmailLog.status == status.strip().lower())
        if date_from is not None:
            filters.append(EmailLog.created_at >= date_from)
        if date_to is not None:
            filters.append(EmailLog.created_at <= date_to)
        return filters

    async def list(
        self,
        *,
        q: Optional[str] = None,
        status: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        sort: str = "-created_at",
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[list[EmailLog], int]:
        filters = self._filters(
            q=q, status=status, date_from=date_from, date_to=date_to
        )
        count_stmt = select(func.count()).select_from(EmailLog)
        if filters:
            count_stmt = count_stmt.where(*filters)
        total = (await self.db.execute(count_stmt)).scalar_one()

        stmt = select(EmailLog).order_by(self._order(sort)).offset(skip).limit(limit)
        if filters:
            stmt = stmt.where(*filters)
        rows = (await self.db.execute(stmt)).scalars().all()
        return list(rows), total