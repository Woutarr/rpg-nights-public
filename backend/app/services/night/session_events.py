"""Session event log queries and summaries."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from typing import Optional
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import func, or_, select
from sqlalchemy.sql.elements import ColumnElement
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.media.entity import AuditLog
from app.domain.night.session_event_schemas import (
    SessionEventDailyBucketRead,
    SessionEventEntryRead,
    SessionEventMonthlyBucketRead,
    SessionEventPlayerRollupRead,
    SessionEventSummaryRead,
    SessionEventWeeklyBucketRead,
)
from app.domain.organization.entity import Organization
from app.domain.user.entity import User
from app.services.csv_export import rows_to_csv_bytes
from app.services.night.session_audit import SESSION_EVENT_ACTIONS
from app.services.night.session_event_read import session_event_from_audit


def _local_date(dt: datetime, tz: ZoneInfo) -> date:
    return dt.astimezone(tz).date()


def _week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())


def iter_week_starts_in_range(
    date_from: datetime, date_to: datetime, tz: ZoneInfo
) -> list[date]:
    start = _week_start(_local_date(date_from, tz))
    end = _week_start(_local_date(date_to, tz))
    weeks: list[date] = []
    cur = start
    while cur <= end:
        weeks.append(cur)
        cur += timedelta(days=7)
    return weeks


def _month_start(day: date) -> date:
    return day.replace(day=1)


def iter_days_in_range(
    date_from: datetime, date_to: datetime, tz: ZoneInfo
) -> list[date]:
    start = _local_date(date_from, tz)
    end = _local_date(date_to, tz)
    days: list[date] = []
    cur = start
    while cur <= end:
        days.append(cur)
        cur += timedelta(days=1)
    return days


def iter_month_starts_in_range(
    date_from: datetime, date_to: datetime, tz: ZoneInfo
) -> list[date]:
    start = _month_start(_local_date(date_from, tz))
    end = _month_start(_local_date(date_to, tz))
    months: list[date] = []
    cur = start
    while cur <= end:
        months.append(cur)
        if cur.month == 12:
            cur = date(cur.year + 1, 1, 1)
        else:
            cur = date(cur.year, cur.month + 1, 1)
    return months


MAX_DAILY_FILL_DAYS = 366

BOOKING_SERIES_ACTIONS = frozenset(
    {
        "booking.confirmed",
        "booking.waitlisted",
        "booking.cancelled",
        "booking.no_show",
        "table.status_changed",
    }
)

ACTION_TO_SERIES_KEY = {
    "booking.confirmed": "signups",
    "booking.waitlisted": "signups",
    "booking.cancelled": "cancellations",
    "booking.no_show": "no_shows",
    "table.status_changed": "status_changes",
}


class SessionEventLogService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    def _filters(
        self,
        organization_id: UUID,
        *,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        action: Optional[str] = None,
        search: Optional[str] = None,
    ):
        filters = [
            AuditLog.organization_id == organization_id,
            AuditLog.action.in_(tuple(SESSION_EVENT_ACTIONS)),
        ]
        if date_from is not None:
            filters.append(AuditLog.created_at >= date_from)
        if date_to is not None:
            filters.append(AuditLog.created_at <= date_to)
        if action:
            filters.append(AuditLog.action == action)
        if search and search.strip():
            pattern = f"%{search.strip()}%"
            player_col = AuditLog.new_data.op("->>")("player_name")
            table_col = AuditLog.new_data.op("->>")("table_title")
            filters.append(
                or_(player_col.ilike(pattern), table_col.ilike(pattern))
            )
        return filters

    def _event_list_filters(
        self,
        organization_id: UUID,
        *,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        action: Optional[str] = None,
        search: Optional[str] = None,
    ):
        filters = [
            AuditLog.organization_id == organization_id,
            AuditLog.action.in_(tuple(SESSION_EVENT_ACTIONS)),
        ]
        if date_from is not None:
            filters.append(AuditLog.created_at >= date_from)
        if date_to is not None:
            filters.append(AuditLog.created_at <= date_to)
        if action:
            filters.append(AuditLog.action == action)
        if search and search.strip():
            pattern = f"%{search.strip()}%"
            player_col = AuditLog.new_data.op("->>")("player_name")
            table_col = AuditLog.new_data.op("->>")("table_title")
            filters.append(
                or_(player_col.ilike(pattern), table_col.ilike(pattern))
            )
        return filters

    def _order_clause(self, sort: str) -> ColumnElement:
        descending = sort.startswith("-")
        key = sort[1:] if descending else sort
        player_name = func.coalesce(AuditLog.new_data.op("->>")("player_name"), "")
        table_title = func.coalesce(AuditLog.new_data.op("->>")("table_title"), "")
        if key == "action":
            col = AuditLog.action
        elif key == "player_name":
            col = player_name
        elif key == "table_title":
            col = table_title
        else:
            col = AuditLog.created_at
        return col.desc() if descending else col.asc()

    async def list_for_organization(
        self,
        organization_id: UUID,
        *,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        action: Optional[str] = None,
        search: Optional[str] = None,
        sort: str = "-created_at",
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[list[SessionEventEntryRead], int]:
        filters = self._event_list_filters(
            organization_id,
            date_from=date_from,
            date_to=date_to,
            action=action,
            search=search,
        )
        total = int(
            (
                await self.db.execute(
                    select(func.count()).select_from(AuditLog).where(*filters)
                )
            ).scalar_one()
        )
        stmt = (
            select(AuditLog, User)
            .outerjoin(User, User.id == AuditLog.user_id)
            .where(*filters)
            .order_by(self._order_clause(sort))
            .offset(skip)
            .limit(limit)
        )
        rows = (await self.db.execute(stmt)).all()
        items = [session_event_from_audit(log, actor) for log, actor in rows]
        return items, total

    async def summary_for_organization(
        self,
        organization_id: UUID,
        *,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        search: Optional[str] = None,
    ) -> SessionEventSummaryRead:
        org = await self.db.get(Organization, organization_id)
        tz_name = org.timezone if org else "UTC"
        try:
            tz = ZoneInfo(tz_name)
        except Exception:
            tz = ZoneInfo("UTC")

        filters = self._filters(
            organization_id,
            date_from=date_from,
            date_to=date_to,
            search=search,
        )
        stmt = select(AuditLog).where(*filters).order_by(AuditLog.created_at)
        logs = list((await self.db.execute(stmt)).scalars().all())

        totals: dict[str, int] = defaultdict(int)
        daily: dict[date, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        weekly: dict[date, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        monthly: dict[date, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        players: dict[UUID, dict] = {}

        for log in logs:
            totals[log.action] += 1
            local_day = log.created_at.astimezone(tz).date()
            week_start = _week_start(local_day)
            month_start = _month_start(local_day)
            if log.action in BOOKING_SERIES_ACTIONS:
                key = ACTION_TO_SERIES_KEY.get(log.action)
                if key:
                    daily[local_day][key] += 1
                    weekly[week_start][key] += 1
                    monthly[month_start][key] += 1

            data = log.new_data or {}
            player_id_raw = data.get("player_user_id")
            if player_id_raw and log.action.startswith("booking."):
                try:
                    player_id = UUID(str(player_id_raw))
                except ValueError:
                    continue
                bucket = players.setdefault(
                    player_id,
                    {
                        "name": str(data.get("player_name") or "Unknown"),
                        "signups": 0,
                        "cancellations": 0,
                        "no_shows": 0,
                    },
                )
                if log.action in ("booking.confirmed", "booking.waitlisted"):
                    bucket["signups"] += 1
                elif log.action == "booking.cancelled":
                    bucket["cancellations"] += 1
                elif log.action == "booking.no_show":
                    bucket["no_shows"] += 1

        if date_from is not None and date_to is not None:
            local_days = iter_days_in_range(date_from, date_to, tz)
            fill_daily = len(local_days) <= MAX_DAILY_FILL_DAYS
            if fill_daily:
                for day in local_days:
                    daily.setdefault(day, defaultdict(int))
                day_keys = local_days
            else:
                day_keys = sorted(daily.keys())

            week_starts = iter_week_starts_in_range(date_from, date_to, tz)
            for wk in week_starts:
                weekly.setdefault(wk, defaultdict(int))

            month_starts = iter_month_starts_in_range(date_from, date_to, tz)
            for mo in month_starts:
                monthly.setdefault(mo, defaultdict(int))
        else:
            day_keys = sorted(daily.keys())
            week_starts = sorted(weekly.keys())
            month_starts = sorted(monthly.keys())

        daily_rows = [
            SessionEventDailyBucketRead(
                day=day,
                signups=daily[day].get("signups", 0),
                cancellations=daily[day].get("cancellations", 0),
                no_shows=daily[day].get("no_shows", 0),
                status_changes=daily[day].get("status_changes", 0),
            )
            for day in day_keys
        ]

        weekly_rows = [
            SessionEventWeeklyBucketRead(
                week_start=wk,
                signups=weekly[wk].get("signups", 0),
                cancellations=weekly[wk].get("cancellations", 0),
                no_shows=weekly[wk].get("no_shows", 0),
                status_changes=weekly[wk].get("status_changes", 0),
            )
            for wk in week_starts
        ]

        monthly_rows = [
            SessionEventMonthlyBucketRead(
                month_start=mo,
                signups=monthly[mo].get("signups", 0),
                cancellations=monthly[mo].get("cancellations", 0),
                no_shows=monthly[mo].get("no_shows", 0),
                status_changes=monthly[mo].get("status_changes", 0),
            )
            for mo in month_starts
        ]

        player_rows = sorted(
            (
                SessionEventPlayerRollupRead(
                    player_user_id=pid,
                    player_name=meta["name"],
                    signups=meta["signups"],
                    cancellations=meta["cancellations"],
                    no_shows=meta["no_shows"],
                )
                for pid, meta in players.items()
            ),
            key=lambda row: (-row.no_shows, -row.cancellations, row.player_name),
        )

        closed_unpaid = sum(
            1
            for log in logs
            if log.action == "table.status_changed"
            and (log.new_data or {}).get("status") == "SESSION_COMPLETED"
        )

        return SessionEventSummaryRead(
            totals={
                "signups": totals.get("booking.confirmed", 0)
                + totals.get("booking.waitlisted", 0),
                "cancellations": totals.get("booking.cancelled", 0),
                "no_shows": totals.get("booking.no_show", 0),
                "status_changes": totals.get("table.status_changed", 0),
                "sessions_closed_unpaid": closed_unpaid,
            },
            daily=daily_rows,
            weekly=weekly_rows,
            monthly=monthly_rows,
            players=player_rows,
        )


def session_events_csv_bytes(items: list[SessionEventEntryRead]) -> bytes:
    header = [
        "created_at_utc",
        "action",
        "player_name",
        "table_title",
        "occurrence_starts_at",
        "actor",
        "status_before",
        "status_after",
        "cancel_cause",
    ]

    def row_cells(row: SessionEventEntryRead) -> list[str]:
        occ = (
            row.occurrence_starts_at.astimezone(timezone.utc).strftime(
                "%Y-%m-%d %H:%M:%S UTC"
            )
            if row.occurrence_starts_at
            else ""
        )
        return [
            row.created_at.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
            row.action,
            row.player_name or "",
            row.table_title or "",
            occ,
            row.actor_name,
            row.status_before or "",
            row.status_after or "",
            row.cancel_cause or "",
        ]

    return rows_to_csv_bytes(header, (row_cells(row) for row in items))