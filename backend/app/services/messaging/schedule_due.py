"""Whether an organisation message schedule is due to send."""
from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.messaging.entity import OrgMessageSchedule
from app.domain.messaging.enums import MessageScheduleKind, MessageType, ScheduleCadence
from app.services.messaging.builder_common import org_has_night_on_local_date
from app.services.messaging.message_types import get_message_definition


async def is_schedule_due(
    db: AsyncSession,
    schedule: OrgMessageSchedule,
    *,
    now_utc: datetime,
    tz_name: str,
) -> bool:
    definition = get_message_definition(MessageType(schedule.message_type))
    if not definition:
        return False
    tz = ZoneInfo(tz_name)
    now_local = now_utc.astimezone(tz)
    if now_local.time() < schedule.local_send_time:
        return False

    if definition.schedule_kind == MessageScheduleKind.DAY_BEFORE:
        tomorrow = now_local.date() + timedelta(days=1)
        return await org_has_night_on_local_date(
            db, schedule.organization_id, tz_name, tomorrow, now_utc
        )

    cadence = schedule.cadence or definition.default_cadence.value
    if cadence == ScheduleCadence.WEEKLY.value:
        weekday = schedule.send_weekday
        if weekday is None:
            weekday = definition.default_send_weekday
        if weekday is None:
            return False
        if now_local.weekday() != weekday:
            return False
    return True


def digest_run_table_ids(digest) -> list[str]:
  from app.domain.messaging.enums import MessageType as MT

  if digest.message_type == MT.CANCELLATIONS:
      ids: list[str] = []
      for line in digest.cancellations:
          if line.occurrence_id:
              ids.append(f"occ:{line.occurrence_id}")
          elif line.table_id:
              ids.append(str(line.table_id))
      return ids
  if digest.date_groups:
      return [
          str(row.table_id)
          for dg in digest.date_groups
          for group in dg.venue_groups
          for row in group.tables
      ]
  return [
      str(row.table_id) for group in digest.venue_groups for row in group.tables
  ]


def digest_has_content(digest, languages: list[str]) -> bool:
    if not languages:
        return False
    return not digest.is_empty