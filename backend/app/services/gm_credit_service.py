"""GM credit ledger, stores, and redemption workflow."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.domain.gm_credit.entity import (
    GmCreditLedgerEntry,
    GmCreditLedgerEntryType,
    GmCreditRedemption,
    GmCreditRedemptionStatus,
    GmCreditStore,
)
from app.domain.night.entity import NightOccurrence, NightTable
from app.domain.organization.entity import Organization, OrganizationMembership
from app.domain.shared.entity import OrganizationMembershipRole
from app.domain.user.entity import User
from app.domain.gm_credit.schemas import (
    GmCreditAdminOverviewRead,
    GmCreditAdminTransactionRead,
    GmCreditBalanceRead,
    GmCreditHostSummaryRead,
    GmCreditLedgerEntryRead,
    GmCreditMyOverviewRead,
    GmCreditRedemptionRead,
    GmCreditStoreRead,
)
from app.services.organization_membership import HOST_ROLES, OrganizationMembershipService


ACTIVE_RESERVE_STATUSES = (
    GmCreditRedemptionStatus.REQUESTED.value,
    GmCreditRedemptionStatus.ACCEPTED.value,
)


def _user_display_name(user: User) -> str:
    return (user.full_name or user.email or "").strip()


class GmCreditService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def _earned_total(self, organization_id: UUID, user_id: UUID) -> int:
        result = await self.db.execute(
            select(func.coalesce(func.sum(GmCreditLedgerEntry.amount), 0)).where(
                GmCreditLedgerEntry.organization_id == organization_id,
                GmCreditLedgerEntry.user_id == user_id,
            )
        )
        return int(result.scalar_one())

    async def _reserved_total(self, organization_id: UUID, user_id: UUID) -> int:
        result = await self.db.execute(
            select(func.coalesce(func.sum(GmCreditRedemption.amount), 0)).where(
                GmCreditRedemption.organization_id == organization_id,
                GmCreditRedemption.user_id == user_id,
                GmCreditRedemption.status.in_(ACTIVE_RESERVE_STATUSES),
            )
        )
        return int(result.scalar_one())

    async def _completed_total(self, organization_id: UUID, user_id: UUID) -> int:
        result = await self.db.execute(
            select(func.coalesce(func.sum(GmCreditRedemption.amount), 0)).where(
                GmCreditRedemption.organization_id == organization_id,
                GmCreditRedemption.user_id == user_id,
                GmCreditRedemption.status == GmCreditRedemptionStatus.COMPLETED.value,
            )
        )
        return int(result.scalar_one())

    async def balance(self, organization_id: UUID, user_id: UUID) -> GmCreditBalanceRead:
        earned = await self._earned_total(organization_id, user_id)
        reserved = await self._reserved_total(organization_id, user_id)
        completed = await self._completed_total(organization_id, user_id)
        available = earned - reserved - completed
        return GmCreditBalanceRead(
            organization_id=organization_id,
            available=available,
            reserved=reserved,
            earned_total=earned,
            completed_total=completed,
        )

    async def award_for_table_close(
        self,
        organization: Organization,
        host_user_id: UUID,
        night_table_id: UUID,
        *,
        amount: int = 1,
    ) -> None:
        if not organization.gm_credits_enabled or amount <= 0:
            return
        entry = GmCreditLedgerEntry(
            organization_id=organization.id,
            user_id=host_user_id,
            entry_type=GmCreditLedgerEntryType.EARNED.value,
            amount=amount,
            night_table_id=night_table_id,
        )
        self.db.add(entry)

    async def list_stores(
        self, organization_id: UUID, *, include_archived: bool = False
    ) -> list[GmCreditStore]:
        query = select(GmCreditStore).where(
            GmCreditStore.organization_id == organization_id
        )
        if not include_archived:
            query = query.where(GmCreditStore.archived_at.is_(None))
        query = query.order_by(GmCreditStore.name)
        result = await self.db.execute(query)
        return list(result.scalars().all())

    def _redemption_to_read(
        self, row: GmCreditRedemption, store: Optional[GmCreditStore] = None
    ) -> GmCreditRedemptionRead:
        st = store or row.store
        return GmCreditRedemptionRead(
            id=row.id,
            organization_id=row.organization_id,
            user_id=row.user_id,
            store_id=row.store_id,
            store_name=st.name if st else "",
            store_url=st.url if st else None,
            amount=row.amount,
            status=row.status,
            created_at=row.created_at,
            accepted_at=row.accepted_at,
            completed_at=row.completed_at,
            cancelled_at=row.cancelled_at,
            rejected_at=row.rejected_at,
        )

    async def _ledger_read_rows(
        self, organization_id: UUID, user_id: UUID
    ) -> list[GmCreditLedgerEntryRead]:
        result = await self.db.execute(
            select(GmCreditLedgerEntry, NightTable, NightOccurrence)
            .outerjoin(NightTable, NightTable.id == GmCreditLedgerEntry.night_table_id)
            .outerjoin(NightOccurrence, NightOccurrence.id == NightTable.occurrence_id)
            .where(
                GmCreditLedgerEntry.organization_id == organization_id,
                GmCreditLedgerEntry.user_id == user_id,
            )
            .order_by(GmCreditLedgerEntry.created_at.desc())
        )
        out: list[GmCreditLedgerEntryRead] = []
        for entry, table, occ in result.all():
            out.append(
                GmCreditLedgerEntryRead(
                    id=entry.id,
                    entry_type=entry.entry_type,
                    amount=entry.amount,
                    created_at=entry.created_at,
                    night_table_id=entry.night_table_id,
                    night_table_title=table.title if table else None,
                    occurrence_starts_at=occ.starts_at if occ else None,
                )
            )
        return out

    async def get_my_overview(
        self, user: User, organization_id: UUID
    ) -> GmCreditMyOverviewRead:
        membership_svc = OrganizationMembershipService(self.db)
        if not await membership_svc.can_host_night_for_org(user, organization_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You cannot access GM credits for this organisation",
            )
        org = await self.db.get(Organization, organization_id)
        if org is None:
            raise HTTPException(status_code=404, detail="Organization not found")

        stores = await self.list_stores(organization_id)
        balance = await self.balance(organization_id, user.id)
        ledger = await self._ledger_read_rows(organization_id, user.id)

        redemptions = await self._list_redemptions_for_user(organization_id, user.id)
        active = next(
            (r for r in redemptions if r.status == GmCreditRedemptionStatus.REQUESTED.value),
            None,
        )

        return GmCreditMyOverviewRead(
            organization_id=organization_id,
            gm_credits_enabled=org.gm_credits_enabled,
            balance=balance,
            stores=[GmCreditStoreRead.model_validate(s) for s in stores],
            ledger=ledger,
            redemptions=redemptions,
            active_request=active,
        )

    async def _list_redemptions_for_user(
        self, organization_id: UUID, user_id: UUID
    ) -> list[GmCreditRedemptionRead]:
        result = await self.db.execute(
            select(GmCreditRedemption)
            .options(selectinload(GmCreditRedemption.store))
            .where(
                GmCreditRedemption.organization_id == organization_id,
                GmCreditRedemption.user_id == user_id,
            )
            .order_by(GmCreditRedemption.created_at.desc())
        )
        return [
            self._redemption_to_read(row) for row in result.scalars().all()
        ]

    async def create_redemption(
        self, user: User, organization_id: UUID, store_id: UUID, amount: int
    ) -> GmCreditRedemptionRead:
        membership_svc = OrganizationMembershipService(self.db)
        if not await membership_svc.can_host_night_for_org(user, organization_id):
            raise HTTPException(status_code=403, detail="Not allowed")

        stores = await self.list_stores(organization_id)
        if not stores:
            raise HTTPException(
                status_code=409,
                detail="No store options are configured yet",
            )

        store = await self._get_active_store(store_id, organization_id)
        balance = await self.balance(organization_id, user.id)
        if amount > balance.available:
            raise HTTPException(status_code=409, detail="Insufficient credits")

        existing = await self.db.execute(
            select(GmCreditRedemption).where(
                GmCreditRedemption.organization_id == organization_id,
                GmCreditRedemption.user_id == user.id,
                GmCreditRedemption.status == GmCreditRedemptionStatus.REQUESTED.value,
            )
        )
        if existing.scalar_one_or_none():
            raise HTTPException(
                status_code=409,
                detail="You already have a pending request",
            )

        row = GmCreditRedemption(
            organization_id=organization_id,
            user_id=user.id,
            store_id=store.id,
            amount=amount,
            status=GmCreditRedemptionStatus.REQUESTED.value,
        )
        self.db.add(row)
        await self.db.commit()
        await self.db.refresh(row, attribute_names=["store"])
        return self._redemption_to_read(row)

    async def _get_active_store(
        self, store_id: UUID, organization_id: UUID
    ) -> GmCreditStore:
        store = await self.db.get(GmCreditStore, store_id)
        if store is None or store.organization_id != organization_id:
            raise HTTPException(status_code=404, detail="Store not found")
        if store.archived_at is not None:
            raise HTTPException(status_code=409, detail="Store is archived")
        return store

    async def _get_owned_request(
        self, redemption_id: UUID, user: User
    ) -> GmCreditRedemption:
        row = await self.db.execute(
            select(GmCreditRedemption)
            .options(selectinload(GmCreditRedemption.store))
            .where(GmCreditRedemption.id == redemption_id)
        )
        redemption = row.scalar_one_or_none()
        if redemption is None:
            raise HTTPException(status_code=404, detail="Request not found")
        if redemption.user_id != user.id:
            raise HTTPException(status_code=403, detail="Not allowed")
        return redemption

    async def update_redemption(
        self,
        user: User,
        redemption_id: UUID,
        store_id: Optional[UUID],
        amount: Optional[int],
    ) -> GmCreditRedemptionRead:
        redemption = await self._get_owned_request(redemption_id, user)
        if redemption.status != GmCreditRedemptionStatus.REQUESTED.value:
            raise HTTPException(status_code=409, detail="Request cannot be edited")

        new_amount = amount if amount is not None else redemption.amount
        new_store_id = store_id if store_id is not None else redemption.store_id
        store = await self._get_active_store(new_store_id, redemption.organization_id)

        balance = await self.balance(redemption.organization_id, user.id)
        other_reserved = balance.reserved - redemption.amount
        available_for_edit = balance.earned_total - balance.completed_total - other_reserved
        if new_amount > available_for_edit:
            raise HTTPException(status_code=409, detail="Insufficient credits")

        redemption.store_id = store.id
        redemption.amount = new_amount
        await self.db.commit()
        await self.db.refresh(redemption, attribute_names=["store"])
        return self._redemption_to_read(redemption)

    async def cancel_redemption(
        self, user: User, redemption_id: UUID
    ) -> GmCreditRedemptionRead:
        redemption = await self._get_owned_request(redemption_id, user)
        if redemption.status != GmCreditRedemptionStatus.REQUESTED.value:
            raise HTTPException(status_code=409, detail="Request cannot be cancelled")
        redemption.status = GmCreditRedemptionStatus.CANCELLED.value
        redemption.cancelled_at = datetime.now(timezone.utc)
        await self.db.commit()
        await self.db.refresh(redemption, attribute_names=["store"])
        return self._redemption_to_read(redemption)

    async def create_store(
        self, organization_id: UUID, name: str, url: Optional[str]
    ) -> GmCreditStore:
        row = GmCreditStore(
            organization_id=organization_id, name=name, url=url or None
        )
        self.db.add(row)
        await self.db.commit()
        await self.db.refresh(row)
        return row

    async def update_store(
        self,
        organization_id: UUID,
        store_id: UUID,
        name: Optional[str],
        url: Optional[str],
    ) -> GmCreditStore:
        store = await self._get_store_or_404(store_id, organization_id)
        if name is not None:
            store.name = name
        if url is not None:
            store.url = url or None
        await self.db.commit()
        await self.db.refresh(store)
        return store

    async def archive_store(self, organization_id: UUID, store_id: UUID) -> GmCreditStore:
        store = await self._get_store_or_404(store_id, organization_id)
        store.archived_at = datetime.now(timezone.utc)
        await self.db.commit()
        await self.db.refresh(store)
        return store

    async def _get_store_or_404(
        self, store_id: UUID, organization_id: UUID
    ) -> GmCreditStore:
        store = await self.db.get(GmCreditStore, store_id)
        if store is None or store.organization_id != organization_id:
            raise HTTPException(status_code=404, detail="Store not found")
        return store

    async def admin_overview(self, organization_id: UUID) -> GmCreditAdminOverviewRead:
        org = await self.db.get(Organization, organization_id)
        if org is None:
            raise HTTPException(status_code=404, detail="Organization not found")

        stores = await self.list_stores(organization_id, include_archived=True)
        hosts = await self._host_summaries(organization_id)
        redemptions = await self._list_org_redemptions(organization_id)

        pending_count = sum(
            1
            for r in redemptions
            if r.status == GmCreditRedemptionStatus.REQUESTED.value
        )

        return GmCreditAdminOverviewRead(
            organization_id=organization_id,
            gm_credits_enabled=org.gm_credits_enabled,
            gm_credit_per_session=org.gm_credit_per_session,
            pending_requested_count=pending_count,
            stores=[GmCreditStoreRead.model_validate(s) for s in stores],
            hosts=hosts,
            redemptions=redemptions,
        )

    async def _host_summaries(
        self, organization_id: UUID
    ) -> list[GmCreditHostSummaryRead]:
        result = await self.db.execute(
            select(OrganizationMembership, User)
            .join(User, User.id == OrganizationMembership.user_id)
            .where(
                OrganizationMembership.organization_id == organization_id,
                OrganizationMembership.role.in_(HOST_ROLES),
            )
            .order_by(User.full_name, User.email)
        )
        summaries: list[GmCreditHostSummaryRead] = []
        for membership, user in result.all():
            balance = await self.balance(organization_id, user.id)
            redemptions = await self._list_redemptions_for_user(organization_id, user.id)
            requested = [
                r
                for r in redemptions
                if r.status == GmCreditRedemptionStatus.REQUESTED.value
            ]
            accepted = [
                r
                for r in redemptions
                if r.status == GmCreditRedemptionStatus.ACCEPTED.value
            ]
            open_request = (requested + accepted)[:1]
            open_req = open_request[0] if open_request else None
            summaries.append(
                GmCreditHostSummaryRead(
                    user_id=user.id,
                    full_name=user.full_name,
                    email=user.email,
                    available=balance.available,
                    reserved=balance.reserved,
                    pending_requested_count=len(requested),
                    open_request=open_req,
                )
            )
        return summaries

    async def _list_org_redemptions(
        self, organization_id: UUID
    ) -> list[GmCreditRedemptionRead]:
        result = await self.db.execute(
            select(GmCreditRedemption)
            .options(selectinload(GmCreditRedemption.store))
            .where(GmCreditRedemption.organization_id == organization_id)
            .order_by(GmCreditRedemption.created_at.desc())
        )
        rows = list(result.scalars().all())
        return [self._redemption_to_read(r) for r in rows]

    async def _get_redemption_admin(
        self, organization_id: UUID, redemption_id: UUID
    ) -> GmCreditRedemption:
        result = await self.db.execute(
            select(GmCreditRedemption)
            .options(selectinload(GmCreditRedemption.store))
            .where(
                GmCreditRedemption.id == redemption_id,
                GmCreditRedemption.organization_id == organization_id,
            )
        )
        row = result.scalar_one_or_none()
        if row is None:
            raise HTTPException(status_code=404, detail="Request not found")
        return row

    async def accept_redemption(
        self, organization_id: UUID, redemption_id: UUID, admin: User
    ) -> GmCreditRedemptionRead:
        redemption = await self._get_redemption_admin(organization_id, redemption_id)
        if redemption.status != GmCreditRedemptionStatus.REQUESTED.value:
            raise HTTPException(status_code=409, detail="Invalid status transition")
        redemption.status = GmCreditRedemptionStatus.ACCEPTED.value
        redemption.accepted_at = datetime.now(timezone.utc)
        redemption.accepted_by_user_id = admin.id
        await self.db.commit()
        await self.db.refresh(redemption, attribute_names=["store"])
        return self._redemption_to_read(redemption)

    async def reject_redemption(
        self, organization_id: UUID, redemption_id: UUID, admin: User
    ) -> GmCreditRedemptionRead:
        redemption = await self._get_redemption_admin(organization_id, redemption_id)
        if redemption.status != GmCreditRedemptionStatus.REQUESTED.value:
            raise HTTPException(status_code=409, detail="Invalid status transition")
        redemption.status = GmCreditRedemptionStatus.REJECTED.value
        redemption.rejected_at = datetime.now(timezone.utc)
        redemption.rejected_by_user_id = admin.id
        await self.db.commit()
        await self.db.refresh(redemption, attribute_names=["store"])
        return self._redemption_to_read(redemption)

    async def complete_redemption(
        self, organization_id: UUID, redemption_id: UUID, admin: User
    ) -> GmCreditRedemptionRead:
        redemption = await self._get_redemption_admin(organization_id, redemption_id)
        if redemption.status != GmCreditRedemptionStatus.ACCEPTED.value:
            raise HTTPException(status_code=409, detail="Invalid status transition")
        redemption.status = GmCreditRedemptionStatus.COMPLETED.value
        redemption.completed_at = datetime.now(timezone.utc)
        redemption.completed_by_user_id = admin.id
        await self.db.commit()
        await self.db.refresh(redemption, attribute_names=["store"])
        return self._redemption_to_read(redemption)

    async def pending_requested_count(self, organization_id: UUID) -> int:
        result = await self.db.execute(
            select(func.count(GmCreditRedemption.id)).where(
                GmCreditRedemption.organization_id == organization_id,
                GmCreditRedemption.status == GmCreditRedemptionStatus.REQUESTED.value,
            )
        )
        return int(result.scalar_one())

    async def list_admin_transactions(
        self,
        organization_id: UUID,
        *,
        q: Optional[str] = None,
        amount: Optional[int] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        sort: str = "-created_at",
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[list[GmCreditAdminTransactionRead], int]:
        ledger_result = await self.db.execute(
            select(GmCreditLedgerEntry, User, NightTable)
            .join(User, User.id == GmCreditLedgerEntry.user_id)
            .outerjoin(NightTable, NightTable.id == GmCreditLedgerEntry.night_table_id)
            .where(GmCreditLedgerEntry.organization_id == organization_id)
        )
        redemption_result = await self.db.execute(
            select(GmCreditRedemption, User, GmCreditStore)
            .join(User, User.id == GmCreditRedemption.user_id)
            .join(GmCreditStore, GmCreditStore.id == GmCreditRedemption.store_id)
            .where(GmCreditRedemption.organization_id == organization_id)
        )

        rows: list[GmCreditAdminTransactionRead] = []
        for entry, user, table in ledger_result.all():
            rows.append(
                GmCreditAdminTransactionRead(
                    id=entry.id,
                    kind=entry.entry_type,
                    amount=entry.amount,
                    created_at=entry.created_at,
                    user_name=_user_display_name(user),
                    user_email=user.email,
                    detail=table.title if table else None,
                    status=None,
                )
            )
        for redemption, user, store in redemption_result.all():
            rows.append(
                GmCreditAdminTransactionRead(
                    id=redemption.id,
                    kind="REDEMPTION",
                    amount=redemption.amount,
                    created_at=redemption.created_at,
                    user_name=_user_display_name(user),
                    user_email=user.email,
                    detail=store.name,
                    status=redemption.status,
                )
            )

        needle = q.strip().lower() if q else None
        if needle:
            rows = [
                r
                for r in rows
                if needle in r.user_name.lower() or needle in r.user_email.lower()
            ]
        if amount is not None:
            rows = [r for r in rows if r.amount == amount]
        if date_from is not None:
            rows = [r for r in rows if r.created_at >= date_from]
        if date_to is not None:
            rows = [r for r in rows if r.created_at <= date_to]

        descending = sort.startswith("-")
        sort_key = sort[1:] if descending else sort
        if sort_key == "user_name":
            rows.sort(
                key=lambda r: r.user_name.lower(),
                reverse=descending,
            )
        elif sort_key == "amount":
            rows.sort(key=lambda r: r.amount, reverse=descending)
        else:
            rows.sort(key=lambda r: r.created_at, reverse=descending)

        total = len(rows)
        page = rows[skip : skip + limit]
        return page, total

    async def user_has_credit_activity(
        self, organization_id: UUID, user_id: UUID
    ) -> bool:
        ledger = await self.db.execute(
            select(GmCreditLedgerEntry.id).where(
                GmCreditLedgerEntry.organization_id == organization_id,
                GmCreditLedgerEntry.user_id == user_id,
            ).limit(1)
        )
        if ledger.scalar_one_or_none():
            return True
        redemptions = await self.db.execute(
            select(GmCreditRedemption.id).where(
                GmCreditRedemption.organization_id == organization_id,
                GmCreditRedemption.user_id == user_id,
            ).limit(1)
        )
        return redemptions.scalar_one_or_none() is not None