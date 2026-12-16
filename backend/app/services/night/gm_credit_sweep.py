"""Award GM credits after occurrence end times."""
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.domain.night.entity import NightOccurrence, NightTable
from app.domain.organization.entity import Organization
from app.domain.shared.entity import NightTableStatus
from app.services.gm_credit_service import GmCreditService


async def award_due_session_credits(db: AsyncSession) -> int:
    now_utc = datetime.now(tz=timezone.utc)
    result = await db.execute(
        select(NightTable, NightOccurrence)
        .join(NightOccurrence, NightTable.occurrence_id == NightOccurrence.id)
        .options(selectinload(NightOccurrence.series))
        .where(
            NightTable.close_credit_awarded.is_(False),
            NightTable.status.in_(
                [
                    NightTableStatus.PUBLISHED.value,
                    NightTableStatus.SESSION_COMPLETED.value,
                    NightTableStatus.COMPLETED.value,
                    NightTableStatus.ARCHIVED.value,
                ]
            ),
            NightOccurrence.ends_at <= now_utc,
        )
    )
    awarded = 0
    credit_svc = GmCreditService(db)
    org_cache: dict[UUID, Organization] = {}
    for table, occ in result.all():
        org_id = occ.series.organization_id
        if org_id not in org_cache:
            org = await db.get(Organization, org_id)
            if org is None:
                continue
            org_cache[org_id] = org
        org = org_cache[org_id]
        if org.archived_at is not None:
            # Left unmarked so the credit is awarded if the organisation is restored.
            continue
        if not org.gm_credits_enabled or org.gm_credit_per_session <= 0:
            table.close_credit_awarded = True
            continue
        await credit_svc.award_for_table_close(
            org,
            table.created_by_user_id,
            table.id,
            amount=org.gm_credit_per_session,
        )
        table.close_credit_awarded = True
        awarded += 1
    if awarded:
        await db.commit()
    return awarded