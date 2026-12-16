"""
Club night API: venues, series, game systems, table proposals, bookings.
"""
from datetime import date, datetime
from zoneinfo import ZoneInfo
from typing import List, Optional
from uuid import UUID

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user
from app.api.deps.night_permissions import assert_can_edit_night_table
from app.api.deps.permissions import assert_same_organization, require_super_admin
from app.services.audit_service import AuditService
from app.services.night.history_export import night_history_admin_csv_bytes
from app.services.night.payment_log import payment_log_csv_bytes, payment_log_entry_from_audit
from app.domain.night.payment_log_schemas import PaginatedPaymentLogResponse
from app.domain.night.session_event_schemas import (
    PaginatedSessionEventsResponse,
    SessionEventSummaryRead,
)
from app.services.night.session_events import (
    SessionEventLogService,
    session_events_csv_bytes,
)
from app.api.v1.endpoint.admin import require_admin
from app.core.database import get_db
from app.domain.night.entity import GameSystem, Venue
from app.domain.night.schemas import (
    GameSystemAdminRead,
    GameSystemCreate,
    GameSystemExternalImageUpdate,
    GameSystemMergeRequest,
    GameSystemRead,
    NightTableExternalImageUpdate,
    MyNightBookingRead,
    NightHistoryDetailRead,
    NightHistoryCopyRequest,
    NightBookingRead,
    NightTablePlayerRead,
    NightOccurrencePlayerVisibilityUpdate,
    NightOccurrenceRead,
    NightOccurrenceRestoreResult,
    NightBlockedResourcesRead,
    NightResourceBlockCreate,
    NightResourceBlockCreateResponse,
    NightResourceBlockDeleteResponse,
    NightResourceBlockRead,
    NightSeriesCreate,
    NightSeriesDeletionPreview,
    NightSeriesDeletionPreview,
    NightSeriesRead,
    SeriesScheduleConflictsResponse,
    NightSeriesUpdate,
    NightTableAdminBookingRead,
    PaginatedNightHistoryAdminResponse,
    PaginatedNightHistoryResponse,
    PaginatedNightTableAdminResponse,
    NightTableAdminRead,
    NightPaymentsNightRead,
    NightPaymentsTableUpdateRead,
    NightTableCloseRequest,
    NightTableAdminStatusRequest,
    NightTableCreate,
    NightTableRead,
    NightTableUpdate,
    RoomCreate,
    RoomRead,
    RoomUpdate,
    RoomTableCreate,
    RoomTableRead,
    RoomTableUpdate,
    NightTableCoGmInviteCreate,
    NightTableCoGmInviteRead,
    NightTableCoGmRead,
    SessionDiscussionMuteUpdate,
    SessionDiscussionPostCreate,
    SessionDiscussionPostRead,
    SessionDiscussionRead,
    VenueCreate,
    VenueRead,
    VenueUpdate,
)
from app.domain.organization.schemas import OrganizationPublicRead
from app.domain.user.entity import User
from app.services.game_system_image_service import GameSystemImageService
from app.services.game_system_image_proposal_service import (
    GameSystemImageProposalService,
)
from app.services.game_system_image_proposal_serialization import proposal_to_read
from app.services.game_system_serialization import (
    game_system_to_read,
    resolve_game_system_image_url,
)
from app.services.night_table_image_service import NightTableImageService
from app.services.night_table_serialization import (
    resolve_cover_image_url,
    resolve_night_table_image_url,
)
from app.services.night.history import NightHistoryService
from app.services.night.payments import NightPaymentCollectorService
from app.services.night.notifications import schedule_night_email_tasks
from app.services.night_service import NightService

router = APIRouter()


def get_night_service(db: AsyncSession = Depends(get_db)) -> NightService:
    return NightService(db)


def get_payment_collector_service(
    db: AsyncSession = Depends(get_db),
) -> NightPaymentCollectorService:
    return NightPaymentCollectorService(db)


def get_history_service(db: AsyncSession = Depends(get_db)) -> NightHistoryService:
    return NightHistoryService(db)


def _history_limit(limit: int, default: int, maximum: int = 100) -> int:
    if limit < 1:
        return default
    return min(limit, maximum)


def _dispatch_night_emails(
    background_tasks: BackgroundTasks, service: NightService
) -> None:
    schedule_night_email_tasks(background_tasks, service.consume_email_tasks())


async def _to_night_table_read(
    service: NightService,
    table,
    *,
    system_name: Optional[str] = None,
    game_system: Optional[GameSystem] = None,
    occ=None,
    current_user: Optional[User] = None,
) -> NightTableRead:
    if game_system is not None:
        system_name = game_system.name
    confirmed, waitlist = await service.booking_counts(table.id)
    organization_id = None
    organization_timezone = None
    occurrence_starts_at = None
    occurrence_ends_at = None
    waitlist_enabled = True
    if occ is not None:
        organization_id = occ.series.organization_id
        organization_timezone = await service._get_org_timezone(organization_id)
        occurrence_starts_at = occ.starts_at
        occurrence_ends_at = occ.ends_at
        waitlist_enabled = bool(getattr(occ.series, "waitlist_enabled", True))
    venue_path = await service.venue_path_for_room_table(table.room_table_id)
    host = None
    confirmed_players = None
    waitlist_players = None
    if current_user is not None:
        host, confirmed_players, waitlist_players = await service.roster_for_table(table)
    from app.services.night.draft_roster import roster_ids_from_json

    draft_ids = roster_ids_from_json(table.draft_roster_user_ids)
    draft_roster_players: Optional[list[NightTablePlayerRead]] = None
    if draft_ids and table.status == "DRAFT":
        from app.domain.user.entity import User
        from app.services.night.participants import player_from_user

        result = await service.db.execute(select(User).where(User.id.in_(draft_ids)))
        by_id = {u.id: u for u in result.scalars().all()}
        draft_roster_players = [
            player_from_user(by_id[uid])
            for uid in draft_ids
            if uid in by_id
        ]
    co_gms = None
    if current_user is not None:
        from app.services.night.co_gm_service import NightCoGmService

        is_primary = current_user.id == table.created_by_user_id
        accepted, pending = await NightCoGmService(service.db).list_for_table(
            table.id, include_pending_for_host=is_primary
        )
        co_gms = accepted + (pending if is_primary else [])
    room_table_max_players = None
    if table.room_table_id:
        from app.services.night.venue_capacity import get_room_table_max_players

        room_table_max_players = await get_room_table_max_players(
            service.db, table.room_table_id
        )
    return NightTableRead(
        id=table.id,
        occurrence_id=table.occurrence_id,
        room_table_id=table.room_table_id,
        game_system_id=table.game_system_id,
        game_system_name=system_name,
        game_system_image_url=resolve_game_system_image_url(game_system),
        table_image_url=resolve_night_table_image_url(table),
        table_image_external_url=table.image_external_url,
        cover_image_url=resolve_cover_image_url(table, game_system),
        created_by_user_id=table.created_by_user_id,
        title=table.title,
        description=table.description,
        language=table.language,
        min_age=table.min_age,
        max_age=table.max_age,
        min_players=table.min_players,
        max_players=table.max_players,
        room_table_max_players=room_table_max_players,
        max_waitlist=table.max_waitlist,
        waitlist_enabled=waitlist_enabled,
        status=table.status,
        cancelled_at=table.cancelled_at,
        confirmed_count=confirmed,
        waitlist_count=waitlist,
        organization_id=organization_id,
        organization_timezone=organization_timezone,
        occurrence_starts_at=occurrence_starts_at,
        occurrence_ends_at=occurrence_ends_at,
        venue_path=venue_path,
        host=host,
        co_gms=co_gms,
        confirmed_players=confirmed_players,
        waitlist_players=waitlist_players,
        draft_roster_user_ids=draft_ids,
        draft_roster_players=draft_roster_players,
    )




# --- Venues (admin write, public read for picker) ---------------------------------

@router.get("/organizations/{organization_id}/venues", response_model=List[VenueRead])
async def list_venues(
    organization_id: UUID,
    service: NightService = Depends(get_night_service),
):
    return await service.list_venues(organization_id)


@router.post("/venues", response_model=VenueRead, status_code=201)
async def create_venue(
    data: VenueCreate,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
    service: NightService = Depends(get_night_service),
):
    await assert_same_organization(current_user, data.organization_id, db)
    venue = await service.create_venue(data.organization_id, data.name, data.address)
    from app.services.audit_service import AuditService

    await AuditService(db).record_org_action(
        actor_id=current_user.id,
        organization_id=data.organization_id,
        action="CREATE",
        entity_type="venue",
        entity_id=venue.id,
        new_data={"name": venue.name},
    )
    await db.commit()
    return venue


@router.patch("/venues/{venue_id}", response_model=VenueRead)
async def update_venue(
    venue_id: UUID,
    data: VenueUpdate,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
    service: NightService = Depends(get_night_service),
):
    await assert_same_organization(
        current_user, await service._venue_organization_id(venue_id), db
    )
    payload = data.model_dump(exclude_unset=True)
    address = payload["address"] if "address" in payload else "__unset__"
    venue = await service.update_venue(
        venue_id,
        name=payload.get("name"),
        address=address,
    )
    await AuditService(db).record_org_action(
        actor_id=current_user.id,
        organization_id=venue.organization_id,
        action="UPDATE",
        entity_type="venue",
        entity_id=venue.id,
        new_data={"name": venue.name, "address": venue.address},
    )
    await db.commit()
    return venue


@router.delete("/venues/{venue_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_venue(
    venue_id: UUID,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
    service: NightService = Depends(get_night_service),
):
    org_id = await service._venue_organization_id(venue_id)
    await assert_same_organization(current_user, org_id, db)
    venue = await service.db.get(Venue, venue_id)
    if venue is None:
        raise HTTPException(status_code=404, detail="Venue not found")
    name = venue.name
    await service.delete_venue(venue_id)
    await AuditService(db).record_org_action(
        actor_id=current_user.id,
        organization_id=org_id,
        action="DELETE",
        entity_type="venue",
        entity_id=venue_id,
        old_data={"name": name},
    )
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/venues/{venue_id}/rooms", response_model=List[RoomRead])
async def list_rooms(
    venue_id: UUID,
    service: NightService = Depends(get_night_service),
):
    return await service.list_rooms(venue_id)


@router.post("/rooms", response_model=RoomRead, status_code=201)
async def create_room(
    data: RoomCreate,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
    service: NightService = Depends(get_night_service),
):
    org_id = await service._venue_organization_id(data.venue_id)
    await assert_same_organization(current_user, org_id, db)
    return await service.create_room(data.venue_id, data.name)


@router.patch("/rooms/{room_id}", response_model=RoomRead)
async def update_room(
    room_id: UUID,
    data: RoomUpdate,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
    service: NightService = Depends(get_night_service),
):
    org_id = await service._room_organization_id(room_id)
    await assert_same_organization(current_user, org_id, db)
    payload = data.model_dump(exclude_unset=True)
    return await service.update_room(room_id, name=payload.get("name"))


@router.delete("/rooms/{room_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_room(
    room_id: UUID,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
    service: NightService = Depends(get_night_service),
):
    org_id = await service._room_organization_id(room_id)
    await assert_same_organization(current_user, org_id, db)
    await service.delete_room(room_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/rooms/{room_id}/tables", response_model=List[RoomTableRead])
async def list_room_tables(
    room_id: UUID,
    service: NightService = Depends(get_night_service),
):
    return await service.list_room_tables(room_id)


@router.post("/room-tables", response_model=RoomTableRead, status_code=201)
async def create_room_table(
    data: RoomTableCreate,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
    service: NightService = Depends(get_night_service),
):
    org_id = await service._room_organization_id(data.room_id)
    await assert_same_organization(current_user, org_id, db)
    return await service.create_room_table(
        data.room_id, data.label, data.max_players
    )


@router.patch("/room-tables/{room_table_id}", response_model=RoomTableRead)
async def update_room_table(
    room_table_id: UUID,
    data: RoomTableUpdate,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
    service: NightService = Depends(get_night_service),
):
    org_id = await service._room_table_organization_id(room_table_id)
    await assert_same_organization(current_user, org_id, db)
    payload = data.model_dump(exclude_unset=True)
    return await service.update_room_table(
        room_table_id,
        label=payload.get("label"),
        max_players=payload.get("max_players"),
    )


@router.delete("/room-tables/{room_table_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_room_table(
    room_table_id: UUID,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
    service: NightService = Depends(get_night_service),
):
    org_id = await service._room_table_organization_id(room_table_id)
    await assert_same_organization(current_user, org_id, db)
    await service.delete_room_table(room_table_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Series (admin) ----------------------------------------------------------------

@router.get("/series/schedule-conflicts", response_model=SeriesScheduleConflictsResponse)
async def list_series_schedule_conflicts(
    organization_id: UUID,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    from app.services.night.series_schedule_conflict import (
        json_ready_conflicts,
        list_org_conflicts,
    )

    await assert_same_organization(current_user, organization_id, db)
    conflicts = await list_org_conflicts(db, organization_id)
    return SeriesScheduleConflictsResponse(conflicts=json_ready_conflicts(conflicts))


@router.get("/series", response_model=List[NightSeriesRead])
async def list_series(
    current_user: User = Depends(require_admin),
    service: NightService = Depends(get_night_service),
):
    admin_org_ids = await service._admin_organization_ids(current_user)
    if admin_org_ids is not None:
        rows = await service.list_series(organization_ids=admin_org_ids)
    else:
        rows = await service.list_series()
    return [await service.build_series_read(s) for s in rows]


@router.post("/series", response_model=NightSeriesRead, status_code=201)
async def create_series(
    data: NightSeriesCreate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
    service: NightService = Depends(get_night_service),
):
    await assert_same_organization(current_user, data.organization_id, db)
    series = await service.create_series(data)
    for bid in service.consume_overlap_email_booking_ids():
        service._queue_email("table_cancelled", booking_id=bid)
    _dispatch_night_emails(background_tasks, service)
    from app.services.audit_service import AuditService

    await AuditService(db).record_org_action(
        actor_id=current_user.id,
        organization_id=data.organization_id,
        action="CREATE",
        entity_type="night_series",
        entity_id=series.id,
        new_data={"name": series.name},
    )
    await db.commit()
    return await service.build_series_read(series)


@router.patch("/series/{series_id}", response_model=NightSeriesRead)
async def update_series(
    series_id: UUID,
    data: NightSeriesUpdate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
    service: NightService = Depends(get_night_service),
):
    series = await service._get_series(series_id)
    await assert_same_organization(current_user, series.organization_id, db)
    old_name = series.name
    updated = await service.update_series(series_id, data)
    for bid in service.consume_overlap_email_booking_ids():
        service._queue_email("table_cancelled", booking_id=bid)
    _dispatch_night_emails(background_tasks, service)
    from app.services.audit_service import AuditService

    await AuditService(db).record_org_action(
        actor_id=current_user.id,
        organization_id=series.organization_id,
        action="UPDATE",
        entity_type="night_series",
        entity_id=series_id,
        old_data={"name": old_name},
        new_data=data.model_dump(exclude_unset=True),
    )
    await db.commit()
    return await service.build_series_read(updated)


@router.get(
    "/series/{series_id}/deletion-preview",
    response_model=NightSeriesDeletionPreview,
)
async def preview_series_deletion(
    series_id: UUID,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
    service: NightService = Depends(get_night_service),
):
    series = await service._get_series(series_id)
    await assert_same_organization(current_user, series.organization_id, db)
    return await service.series_deletion_preview(series_id)


@router.delete("/series/{series_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_series(
    series_id: UUID,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
    service: NightService = Depends(get_night_service),
):
    series = await service._get_series(series_id)
    organization_id, name = series.organization_id, series.name
    await assert_same_organization(current_user, organization_id, db)
    await service.delete_series(series_id)
    _dispatch_night_emails(background_tasks, service)
    from app.services.audit_service import AuditService

    await AuditService(db).record_org_action(
        actor_id=current_user.id,
        organization_id=organization_id,
        action="DELETE",
        entity_type="night_series",
        entity_id=series_id,
        old_data={"name": name},
    )
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/series/{series_id}/deletion-preview",
    response_model=NightSeriesDeletionPreview,
)
async def preview_series_deletion(
    series_id: UUID,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
    service: NightService = Depends(get_night_service),
):
    series = await service._get_series(series_id)
    await assert_same_organization(current_user, series.organization_id, db)
    return await service.series_deletion_preview(series_id)


@router.delete("/series/{series_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_series(
    series_id: UUID,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
    service: NightService = Depends(get_night_service),
):
    series = await service._get_series(series_id)
    organization_id, name = series.organization_id, series.name
    await assert_same_organization(current_user, organization_id, db)
    await service.delete_series(series_id)
    _dispatch_night_emails(background_tasks, service)
    from app.services.audit_service import AuditService

    await AuditService(db).record_org_action(
        actor_id=current_user.id,
        organization_id=organization_id,
        action="DELETE",
        entity_type="night_series",
        entity_id=series_id,
        old_data={"name": name},
    )
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/occurrences/{occurrence_id}/cancel", response_model=NightOccurrenceRead)
async def cancel_occurrence(
    occurrence_id: UUID,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
    service: NightService = Depends(get_night_service),
):
    occ = await service._get_occurrence(occurrence_id)
    await assert_same_organization(current_user, occ.series.organization_id, db)
    occ = await service.cancel_occurrence(occurrence_id)
    _dispatch_night_emails(background_tasks, service)
    tz = await service._get_org_timezone(occ.series.organization_id)
    return await service.build_occurrence_read(
        occ,
        organization_timezone=tz,
        bookable=False,
    )


@router.post(
    "/occurrences/{occurrence_id}/restore",
    response_model=NightOccurrenceRestoreResult,
)
async def restore_occurrence(
    occurrence_id: UUID,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
    service: NightService = Depends(get_night_service),
):
    occ = await service._get_occurrence(occurrence_id)
    await assert_same_organization(current_user, occ.series.organization_id, db)
    result = await service.restore_occurrence(occurrence_id)
    _dispatch_night_emails(background_tasks, service)
    return NightOccurrenceRestoreResult(
        occurrence_id=occurrence_id,
        skipped_table_ids=[UUID(x) for x in result["skipped_table_ids"]],
        restored_booking_count=result["restored_booking_count"],
    )


@router.get(
    "/series/{series_id}/occurrences",
    response_model=List[NightOccurrenceRead],
)
async def list_series_occurrences_admin(
    series_id: UUID,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
    service: NightService = Depends(get_night_service),
):
    series = await service._get_series(series_id)
    await assert_same_organization(current_user, series.organization_id, db)
    tz = await service._get_org_timezone(series.organization_id)
    rows = await service.list_series_occurrences_admin(series_id)
    from app.services.night.series_locations import batch_series_room_table_ids

    grants_cache = await batch_series_room_table_ids(
        service.db, {series_id}
    )
    out: list[NightOccurrenceRead] = []
    for occ, bookable in rows:
        out.append(
            await service.build_occurrence_read(
                occ,
                organization_timezone=tz,
                bookable=bookable,
                grants_cache=grants_cache,
            )
        )
    return out


@router.patch(
    "/occurrences/{occurrence_id}/player-visibility",
    response_model=NightOccurrenceRead,
)
async def update_occurrence_player_visibility(
    occurrence_id: UUID,
    body: NightOccurrencePlayerVisibilityUpdate,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
    service: NightService = Depends(get_night_service),
):
    occ = await service._get_occurrence(occurrence_id)
    await assert_same_organization(current_user, occ.series.organization_id, db)
    updated = await service.set_occurrence_player_visibility(
        occurrence_id, body.player_visibility.value
    )
    tz = await service._get_org_timezone(occ.series.organization_id)
    now_utc = datetime.now(tz=ZoneInfo("UTC"))
    series = await service._get_series(updated.series_id)
    bookable = service.is_occurrence_player_visible(series, updated, now_utc, tz)
    updated_occ = await service._get_occurrence(updated.id)
    return await service.build_occurrence_read(
        updated_occ,
        organization_timezone=tz,
        bookable=bookable,
    )


@router.get(
    "/occurrences/{occurrence_id}/resource-blocks",
    response_model=List[NightResourceBlockRead],
)
async def list_resource_blocks(
    occurrence_id: UUID,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
    service: NightService = Depends(get_night_service),
):
    from app.services.night.resource_block_service import NightResourceBlockService

    occ = await service._get_occurrence(occurrence_id)
    await assert_same_organization(current_user, occ.series.organization_id, db)
    return await NightResourceBlockService(db).list_blocks(occurrence_id)


@router.post(
    "/occurrences/{occurrence_id}/resource-blocks",
    response_model=NightResourceBlockCreateResponse,
    status_code=201,
)
async def create_resource_block(
    occurrence_id: UUID,
    body: NightResourceBlockCreate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
    service: NightService = Depends(get_night_service),
):
    from app.services.night.resource_block_service import NightResourceBlockService

    occ = await service._get_occurrence(occurrence_id)
    await assert_same_organization(current_user, occ.series.organization_id, db)
    if body.occurrence_id != occurrence_id:
        raise HTTPException(status_code=400, detail="occurrence_id mismatch")
    block_svc = NightResourceBlockService(db)
    block, cancelled = await block_svc.create_block(body)
    for bid in block_svc.consume_email_booking_ids():
        service._queue_email("table_cancelled", booking_id=bid)
    _dispatch_night_emails(background_tasks, service)
    return NightResourceBlockCreateResponse(block=block, tables_cancelled=cancelled)


@router.delete(
    "/occurrences/{occurrence_id}/resource-blocks/{block_id}",
    response_model=NightResourceBlockDeleteResponse,
)
async def delete_resource_block(
    occurrence_id: UUID,
    block_id: UUID,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
    service: NightService = Depends(get_night_service),
):
    from app.services.night.resource_block_service import NightResourceBlockService

    occ = await service._get_occurrence(occurrence_id)
    await assert_same_organization(current_user, occ.series.organization_id, db)
    block_svc = NightResourceBlockService(db)
    result = await block_svc.delete_block(block_id)
    for bid in block_svc.consume_email_booking_ids():
        service._queue_email("booking_confirmed", booking_id=bid)
    _dispatch_night_emails(background_tasks, service)
    return NightResourceBlockDeleteResponse(
        tables_restored=result["tables_restored"],
        restored_booking_count=result["restored_booking_count"],
        skipped_table_ids=[UUID(x) for x in result["skipped_table_ids"]],
    )


# --- Public organisers, occurrences & tables ---------------------------------------

@router.get("/organizers", response_model=List[OrganizationPublicRead])
async def list_night_organizers(
    current_user: User = Depends(get_current_active_user),
    service: NightService = Depends(get_night_service),
):
    return await service.list_night_organizers(current_user)


@router.get("/organizers/host", response_model=List[OrganizationPublicRead])
async def list_host_night_organizers(
    current_user: User = Depends(get_current_active_user),
    service: NightService = Depends(get_night_service),
):
    return await service.list_host_organizers(current_user)


@router.get("/occurrences/open", response_model=List[NightOccurrenceRead])
async def list_open_occurrences(
    organization_id: Optional[UUID] = None,
    current_user: User = Depends(get_current_active_user),
    service: NightService = Depends(get_night_service),
):
    occurrences = await service.list_open_occurrences(
        organization_id=organization_id,
        viewer=current_user,
    )
    org_tz = await service._org_timezones(
        {occ.series.organization_id for occ in occurrences}
    )
    from app.services.night.series_locations import batch_series_room_table_ids

    grants_cache = await batch_series_room_table_ids(
        service.db, {occ.series_id for occ in occurrences}
    )
    out: list[NightOccurrenceRead] = []
    for occ in occurrences:
        out.append(
            await service.build_occurrence_read(
                occ,
                organization_timezone=org_tz.get(
                    occ.series.organization_id, "Europe/Amsterdam"
                ),
                grants_cache=grants_cache,
            )
        )
    return out


@router.get(
    "/occurrences/{occurrence_id}/tables",
    response_model=List[NightTableRead],
    response_model_exclude_none=True,
)
async def list_occurrence_tables(
    occurrence_id: UUID,
    current_user: User = Depends(get_current_active_user),
    service: NightService = Depends(get_night_service),
):
    occ = await service._get_occurrence(occurrence_id)
    if not await service._user_can_access_org_nights(
        current_user, occ.series.organization_id
    ):
        return []

    tables = await service.list_tables_for_occurrence(occurrence_id)
    out: list[NightTableRead] = []
    for t in tables:
        system = None
        if t.game_system_id:
            system = await service._get_game_system(t.game_system_id)
        out.append(
            await _to_night_table_read(
                service,
                t,
                game_system=system,
                occ=occ,
                current_user=current_user,
            )
        )
    return out


# --- Session history (routes before /tables/{id}) ------------------------------------

@router.get("/history/played", response_model=PaginatedNightHistoryResponse)
async def list_played_session_history(
    skip: int = 0,
    limit: int = 20,
    current_user: User = Depends(get_current_active_user),
    history: NightHistoryService = Depends(get_history_service),
):
    items, total = await history.list_played(
        current_user,
        skip=skip,
        limit=_history_limit(limit, 20),
    )
    return PaginatedNightHistoryResponse(items=items, total=total)


@router.get("/history/hosted", response_model=PaginatedNightHistoryResponse)
async def list_hosted_session_history(
    skip: int = 0,
    limit: int = 20,
    current_user: User = Depends(get_current_active_user),
    history: NightHistoryService = Depends(get_history_service),
):
    items, total = await history.list_hosted(
        current_user,
        skip=skip,
        limit=_history_limit(limit, 20),
    )
    return PaginatedNightHistoryResponse(items=items, total=total)


@router.get(
    "/history/tables/{night_table_id}",
    response_model=NightHistoryDetailRead,
)
async def get_session_history_detail(
    night_table_id: UUID,
    current_user: User = Depends(get_current_active_user),
    history: NightHistoryService = Depends(get_history_service),
):
    return await history.get_detail(night_table_id, current_user)


@router.post(
    "/history/tables/{night_table_id}/copy",
    response_model=NightTableRead,
    status_code=201,
    response_model_exclude_none=True,
)
async def copy_session_from_history(
    night_table_id: UUID,
    data: NightHistoryCopyRequest,
    current_user: User = Depends(get_current_active_user),
    history: NightHistoryService = Depends(get_history_service),
    service: NightService = Depends(get_night_service),
):
    detail = await history.get_detail(night_table_id, current_user)
    if detail.viewer_role != "HOST":
        raise HTTPException(status_code=404, detail="Night table not found")
    table = await service.copy_table_from_history(
        night_table_id,
        data.occurrence_id,
        data.user_ids,
        current_user,
    )
    system = None
    if table.game_system_id:
        system = await service._get_game_system(table.game_system_id)
    occ = await service._get_occurrence(table.occurrence_id)
    return await _to_night_table_read(
        service,
        table,
        game_system=system,
        occ=occ,
        current_user=current_user,
    )


@router.get(
    "/organizations/{organization_id}/eligible-players",
    response_model=List[NightTablePlayerRead],
)
async def list_eligible_table_players(
    organization_id: UUID,
    min_age: Optional[int] = Query(None, ge=0, le=99),
    max_age: Optional[int] = Query(None, ge=0, le=99),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    from app.api.deps.night_permissions import assert_can_host_tables_for_org
    from app.services.night.draft_roster import list_eligible_table_players as list_players
    await assert_can_host_tables_for_org(current_user, organization_id, db)
    rows = await list_players(
        db,
        organization_id=organization_id,
        host_user_id=current_user.id,
        min_age=min_age,
        max_age=max_age,
    )
    if not rows:
        return []
    user_ids = [uid for uid, _ in rows]
    from app.domain.user.entity import User as UserModel

    result = await db.execute(
        select(UserModel).where(UserModel.id.in_(user_ids))
    )
    by_id = {u.id: u for u in result.scalars().all()}
    from app.services.night.participants import player_from_user

    return [
        player_from_user(by_id[uid])
        for uid, _ in rows
        if uid in by_id
    ]


@router.get("/payments", response_model=NightPaymentsNightRead)
async def get_payments_night(
    organization_id: UUID = Query(...),
    date: Optional[date] = Query(None),
    current_user: User = Depends(get_current_active_user),
    payments: NightPaymentCollectorService = Depends(get_payment_collector_service),
):
    return await payments.list_night(current_user, organization_id, date)


@router.post(
    "/payments/tables/{night_table_id}",
    response_model=NightPaymentsTableUpdateRead,
)
async def collector_update_table_payments(
    night_table_id: UUID,
    data: NightTableCloseRequest,
    current_user: User = Depends(get_current_active_user),
    night: NightService = Depends(get_night_service),
    payments: NightPaymentCollectorService = Depends(get_payment_collector_service),
):
    await night.collector_update_table_payments(night_table_id, current_user, data)
    return await payments.table_update_read(night_table_id)


@router.get(
    "/admin/payment-log",
    response_model=PaginatedPaymentLogResponse,
    responses={200: {"content": {"text/csv": {}}}},
)
async def list_admin_payment_log(
    organization_id: UUID = Query(...),
    date_from: Optional[datetime] = Query(None),
    date_to: Optional[datetime] = Query(None),
    search: Optional[str] = None,
    sort: str = Query("-created_at"),
    skip: int = 0,
    limit: int = Query(50, le=500),
    format: Optional[str] = Query(None),
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    await assert_same_organization(current_user, organization_id, db)
    csv_export = format and format.lower() == "csv"
    effective_skip = 0 if csv_export else skip
    effective_limit = 50_000 if csv_export else limit
    svc = AuditService(db)
    rows, total = await svc.list_payment_log_for_organization(
        organization_id,
        date_from=date_from,
        date_to=date_to,
        search=search,
        sort=sort,
        skip=effective_skip,
        limit=effective_limit,
    )
    items = [payment_log_entry_from_audit(log, actor) for log, actor in rows]
    if csv_export:
        body = payment_log_csv_bytes(items)
        return Response(
            content=body,
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": 'attachment; filename="payment-log.csv"',
            },
        )
    return PaginatedPaymentLogResponse(items=items, total=total)


@router.get(
    "/admin/session-events",
    response_model=PaginatedSessionEventsResponse,
    responses={200: {"content": {"text/csv": {}}}},
)
async def list_admin_session_events(
    organization_id: UUID = Query(...),
    date_from: Optional[datetime] = Query(None),
    date_to: Optional[datetime] = Query(None),
    action: Optional[str] = Query(None),
    search: Optional[str] = None,
    sort: str = Query("-created_at"),
    skip: int = 0,
    limit: int = Query(50, le=500),
    format: Optional[str] = Query(None),
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    await assert_same_organization(current_user, organization_id, db)
    csv_export = format and format.lower() == "csv"
    effective_skip = 0 if csv_export else skip
    effective_limit = 50_000 if csv_export else limit
    svc = SessionEventLogService(db)
    items, total = await svc.list_for_organization(
        organization_id,
        date_from=date_from,
        date_to=date_to,
        action=action,
        search=search,
        sort=sort,
        skip=effective_skip,
        limit=effective_limit,
    )
    if csv_export:
        body = session_events_csv_bytes(items)
        return Response(
            content=body,
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": 'attachment; filename="session-events.csv"',
            },
        )
    return PaginatedSessionEventsResponse(items=items, total=total)


@router.get(
    "/admin/session-events/summary",
    response_model=SessionEventSummaryRead,
)
async def admin_session_events_summary(
    organization_id: UUID = Query(...),
    date_from: Optional[datetime] = Query(None),
    date_to: Optional[datetime] = Query(None),
    search: Optional[str] = Query(None),
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    await assert_same_organization(current_user, organization_id, db)
    svc = SessionEventLogService(db)
    return await svc.summary_for_organization(
        organization_id,
        date_from=date_from,
        date_to=date_to,
        search=search,
    )


@router.get(
    "/admin/history",
    response_model=PaginatedNightHistoryAdminResponse,
    responses={200: {"content": {"text/csv": {}}}},
)
async def list_admin_session_history(
    search: Optional[str] = None,
    organization_id: Optional[UUID] = None,
    game_system_id: Optional[UUID] = None,
    host_user_id: Optional[UUID] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    status: Optional[str] = Query(None, alias="status"),
    attention: Optional[str] = None,
    skip: int = 0,
    limit: int = 50,
    sort: str = "-starts_at",
    format: Optional[str] = Query(None),
    current_user: User = Depends(require_admin),
    history: NightHistoryService = Depends(get_history_service),
):
    att: Optional[str] = None
    if attention in ("unpaid", "started", "cancelled"):
        att = attention
    csv_export = format and format.lower() == "csv"
    effective_skip = 0 if csv_export else skip
    effective_limit = 50_000 if csv_export else _history_limit(limit, 50)
    items, total = await history.list_admin(
        current_user,
        organization_id=organization_id,
        search=search,
        game_system_id=game_system_id,
        host_user_id=host_user_id,
        date_from=date_from,
        date_to=date_to,
        status_filter=status,
        attention=att,
        sort=sort,
        skip=effective_skip,
        limit=effective_limit,
    )
    if csv_export:
        body = night_history_admin_csv_bytes(items)
        return Response(
            content=body,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="sessions.csv"'},
        )
    return PaginatedNightHistoryAdminResponse(items=items, total=total)


@router.get(
    "/tables/{night_table_id}",
    response_model=NightTableRead,
    response_model_exclude_none=True,
)
async def get_night_table(
    night_table_id: UUID,
    current_user: User = Depends(get_current_active_user),
    service: NightService = Depends(get_night_service),
):
    table, system, occ = await service.get_table_detail(
        night_table_id, viewer=current_user
    )
    return await _to_night_table_read(
        service,
        table,
        game_system=system,
        occ=occ,
        current_user=current_user,
    )


@router.get("/tables/{night_table_id}/my-booking", response_model=Optional[NightBookingRead])
async def get_my_night_booking(
    night_table_id: UUID,
    current_user: User = Depends(get_current_active_user),
    service: NightService = Depends(get_night_service),
):
    await service.get_table_detail(night_table_id, viewer=current_user)
    booking = await service.get_my_booking(night_table_id, current_user.id)
    if not booking:
        return None
    return NightBookingRead.model_validate(booking)


@router.get("/occurrences/{occurrence_id}/taken-tables")
async def taken_tables_for_occurrence(
    occurrence_id: UUID,
    service: NightService = Depends(get_night_service),
):
    ids = await service.taken_room_table_ids_for_occurrence(occurrence_id)
    return {"room_table_ids": [str(i) for i in ids]}


@router.get(
    "/occurrences/{occurrence_id}/blocked-resources",
    response_model=NightBlockedResourcesRead,
)
async def blocked_resources_for_occurrence(
    occurrence_id: UUID,
    db: AsyncSession = Depends(get_db),
    service: NightService = Depends(get_night_service),
):
    from app.services.night.resource_block_service import NightResourceBlockService

    await service._get_occurrence(occurrence_id)
    venue_ids, room_ids, room_table_ids = await NightResourceBlockService(
        db
    ).blocked_resource_ids(occurrence_id)
    return NightBlockedResourcesRead(
        venue_ids=sorted(venue_ids),
        room_ids=sorted(room_ids),
        room_table_ids=sorted(room_table_ids),
    )


# --- Game systems ------------------------------------------------------------------

@router.get("/game-systems", response_model=List[GameSystemRead])
async def search_game_systems(
    q: str = Query("", max_length=100),
    limit: int = Query(20, ge=1, le=50),
    service: NightService = Depends(get_night_service),
):
    rows = await service.search_game_systems(q, limit)
    return [game_system_to_read(row) for row in rows]


@router.post("/game-systems", response_model=GameSystemRead, status_code=201)
async def create_game_system(
    data: GameSystemCreate,
    current_user: User = Depends(get_current_active_user),
    service: NightService = Depends(get_night_service),
):
    system = await service.get_or_create_game_system(data)
    return game_system_to_read(system)


@router.get("/game-systems/all", response_model=List[GameSystemAdminRead])
async def list_all_game_systems(
    _: User = Depends(require_super_admin),
    service: NightService = Depends(get_night_service),
    db: AsyncSession = Depends(get_db),
):
    rows = await service.list_game_systems_admin()
    proposal_svc = GameSystemImageProposalService(db)
    pending_by_system = await proposal_svc.list_pending_grouped()
    out: list[GameSystemAdminRead] = []
    for row in rows:
        base = game_system_to_read(row)
        proposals = pending_by_system.get(row.id, [])
        out.append(
            GameSystemAdminRead(
                **base.model_dump(),
                pending_image_proposals=[
                    proposal_to_read(p) for p in proposals
                ],
            )
        )
    return out


@router.post(
    "/game-systems/image-proposals/{proposal_id}/accept",
    response_model=GameSystemRead,
)
async def accept_game_system_image_proposal(
    proposal_id: UUID,
    _: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    svc = GameSystemImageProposalService(db)
    system = await svc.accept(proposal_id)
    await db.commit()
    await db.refresh(system)
    return game_system_to_read(system)


@router.post(
    "/game-systems/image-proposals/{proposal_id}/dismiss",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def dismiss_game_system_image_proposal(
    proposal_id: UUID,
    _: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    svc = GameSystemImageProposalService(db)
    await svc.dismiss(proposal_id)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/game-systems/merge", response_model=GameSystemRead)
async def merge_game_systems(
    data: GameSystemMergeRequest,
    _: User = Depends(require_super_admin),
    service: NightService = Depends(get_night_service),
):
    system = await service.merge_game_systems(data)
    return game_system_to_read(system)


@router.post("/game-systems/{game_system_id}/image", response_model=GameSystemRead)
async def upload_game_system_image(
    game_system_id: UUID,
    file: UploadFile = File(...),
    current_user: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(GameSystem).where(GameSystem.id == game_system_id))
    game_system = result.scalar_one_or_none()
    if not game_system:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Game system not found")
    body = await file.read()
    svc = GameSystemImageService(db)
    game_system = await svc.set_image(
        game_system,
        current_user.id,
        body,
        file.filename or "cover",
        file.content_type,
    )
    await db.commit()
    await db.refresh(game_system)
    return game_system_to_read(game_system)


@router.delete("/game-systems/{game_system_id}/image", response_model=GameSystemRead)
async def delete_game_system_image(
    game_system_id: UUID,
    _: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(GameSystem).where(GameSystem.id == game_system_id))
    game_system = result.scalar_one_or_none()
    if not game_system:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Game system not found")
    svc = GameSystemImageService(db)
    game_system = await svc.delete_image(game_system)
    await db.commit()
    await db.refresh(game_system)
    return game_system_to_read(game_system)


@router.patch(
    "/game-systems/{game_system_id}/image-url",
    response_model=GameSystemRead,
)
async def set_game_system_image_url(
    game_system_id: UUID,
    data: GameSystemExternalImageUpdate,
    _: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(GameSystem).where(GameSystem.id == game_system_id))
    game_system = result.scalar_one_or_none()
    if not game_system:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Game system not found")
    svc = GameSystemImageService(db)
    game_system = await svc.set_external_url(game_system, data.image_url)
    await db.commit()
    await db.refresh(game_system)
    return game_system_to_read(game_system)


# --- GM proposals ------------------------------------------------------------------

@router.post(
    "/tables",
    response_model=NightTableRead,
    status_code=201,
    response_model_exclude_none=True,
)
async def create_night_table(
    data: NightTableCreate,
    current_user: User = Depends(get_current_active_user),
    service: NightService = Depends(get_night_service),
):
    table = await service.create_table(data, current_user)
    system = None
    if table.game_system_id:
        system = await service._get_game_system(table.game_system_id)
    occ = (
        await service._get_occurrence(table.occurrence_id)
        if table.occurrence_id
        else None
    )
    return await _to_night_table_read(
        service,
        table,
        game_system=system,
        occ=occ,
        current_user=current_user,
    )


@router.patch(
    "/tables/{night_table_id}",
    response_model=NightTableRead,
    response_model_exclude_none=True,
)
async def update_night_table(
    night_table_id: UUID,
    data: NightTableUpdate,
    current_user: User = Depends(get_current_active_user),
    service: NightService = Depends(get_night_service),
):
    table = await service.update_table(night_table_id, current_user, data)
    system = None
    if table.game_system_id:
        system = await service._get_game_system(table.game_system_id)
    occ = (
        await service._get_occurrence(table.occurrence_id)
        if table.occurrence_id
        else None
    )
    return await _to_night_table_read(
        service,
        table,
        game_system=system,
        occ=occ,
        current_user=current_user,
    )


@router.post("/tables/{night_table_id}/image", response_model=NightTableRead)
async def upload_night_table_image(
    night_table_id: UUID,
    file: UploadFile = File(...),
    suggest_as_default: bool = Form(False),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
    service: NightService = Depends(get_night_service),
):
    table = await service._get_night_table(night_table_id)
    await assert_can_edit_night_table(current_user, table, db)
    if table.status not in ("DRAFT", "PUBLISHED"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This table can no longer be edited",
        )
    body = await file.read()
    img_svc = NightTableImageService(db)
    table = await img_svc.set_image(
        table,
        current_user.id,
        body,
        file.filename or "cover",
        file.content_type,
    )
    proposal_svc = GameSystemImageProposalService(db)
    await proposal_svc.maybe_create_from_table(
        table,
        submitted_by_user_id=current_user.id,
        suggest_as_default=suggest_as_default,
    )
    await db.commit()
    await db.refresh(table)
    system = None
    if table.game_system_id:
        system = await service._get_game_system(table.game_system_id)
    occ = (
        await service._get_occurrence(table.occurrence_id)
        if table.occurrence_id
        else None
    )
    return await _to_night_table_read(
        service, table, game_system=system, occ=occ, current_user=current_user
    )


@router.delete("/tables/{night_table_id}/image", response_model=NightTableRead)
async def delete_night_table_image(
    night_table_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
    service: NightService = Depends(get_night_service),
):
    table = await service._get_night_table(night_table_id)
    await assert_can_edit_night_table(current_user, table, db)
    img_svc = NightTableImageService(db)
    table = await img_svc.delete_image(table)
    await db.commit()
    await db.refresh(table)
    system = None
    if table.game_system_id:
        system = await service._get_game_system(table.game_system_id)
    occ = (
        await service._get_occurrence(table.occurrence_id)
        if table.occurrence_id
        else None
    )
    return await _to_night_table_read(
        service, table, game_system=system, occ=occ, current_user=current_user
    )


@router.patch(
    "/tables/{night_table_id}/image-url",
    response_model=NightTableRead,
)
async def set_night_table_image_url(
    night_table_id: UUID,
    data: NightTableExternalImageUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
    service: NightService = Depends(get_night_service),
):
    table = await service._get_night_table(night_table_id)
    await assert_can_edit_night_table(current_user, table, db)
    if table.status not in ("DRAFT", "PUBLISHED"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This table can no longer be edited",
        )
    img_svc = NightTableImageService(db)
    table = await img_svc.set_external_url(table, data.image_url)
    proposal_svc = GameSystemImageProposalService(db)
    await proposal_svc.maybe_create_from_table(
        table,
        submitted_by_user_id=current_user.id,
        suggest_as_default=data.suggest_as_default,
    )
    await db.commit()
    await db.refresh(table)
    system = None
    if table.game_system_id:
        system = await service._get_game_system(table.game_system_id)
    occ = (
        await service._get_occurrence(table.occurrence_id)
        if table.occurrence_id
        else None
    )
    return await _to_night_table_read(
        service, table, game_system=system, occ=occ, current_user=current_user
    )


@router.post(
    "/tables/{night_table_id}/publish",
    response_model=NightTableRead,
    response_model_exclude_none=True,
)
async def publish_night_table(
    night_table_id: UUID,
    current_user: User = Depends(get_current_active_user),
    service: NightService = Depends(get_night_service),
):
    table = await service.publish_table(night_table_id, current_user)
    system = None
    if table.game_system_id:
        system = await service._get_game_system(table.game_system_id)
    occ = await service._get_occurrence(table.occurrence_id)
    return await _to_night_table_read(
        service,
        table,
        game_system=system,
        occ=occ,
        current_user=current_user,
    )


@router.post(
    "/tables/{night_table_id}/cancel",
    response_model=NightTableRead,
    response_model_exclude_none=True,
)
async def cancel_night_table(
    night_table_id: UUID,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_active_user),
    service: NightService = Depends(get_night_service),
):
    table = await service.cancel_table(night_table_id, current_user)
    _dispatch_night_emails(background_tasks, service)
    system = None
    if table.game_system_id:
        system = await service._get_game_system(table.game_system_id)
    occ = (
        await service._get_occurrence(table.occurrence_id)
        if table.occurrence_id
        else None
    )
    return await _to_night_table_read(
        service,
        table,
        game_system=system,
        occ=occ,
        current_user=current_user,
    )


@router.post(
    "/tables/{night_table_id}/restore",
    response_model=NightTableRead,
    response_model_exclude_none=True,
)
async def restore_night_table(
    night_table_id: UUID,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_active_user),
    service: NightService = Depends(get_night_service),
):
    table = await service.restore_table(night_table_id, current_user)
    _dispatch_night_emails(background_tasks, service)
    system = None
    if table.game_system_id:
        system = await service._get_game_system(table.game_system_id)
    occ = (
        await service._get_occurrence(table.occurrence_id)
        if table.occurrence_id
        else None
    )
    return await _to_night_table_read(
        service,
        table,
        game_system=system,
        occ=occ,
        current_user=current_user,
    )


@router.get("/admin/tables", response_model=PaginatedNightTableAdminResponse)
async def list_admin_night_tables(
    search: Optional[str] = None,
    status: Optional[str] = Query(None, alias="status"),
    organization_id: Optional[UUID] = None,
    attention: Optional[str] = None,
    skip: int = 0,
    limit: int = 50,
    sort: str = "-starts_at",
    current_user: User = Depends(require_admin),
    service: NightService = Depends(get_night_service),
):
    att: Optional[str] = None
    if attention in ("unpaid", "started", "cancelled"):
        att = attention
    items, total = await service.list_tables_admin(
        current_user,
        search=search,
        status_filter=status,
        organization_id=organization_id,
        attention=att,
        skip=skip,
        limit=limit,
        sort=sort,
    )
    return PaginatedNightTableAdminResponse(items=items, total=total)


@router.get(
    "/admin/tables/{night_table_id}/bookings",
    response_model=List[NightTableAdminBookingRead],
)
async def list_admin_table_bookings(
    night_table_id: UUID,
    current_user: User = Depends(require_admin),
    service: NightService = Depends(get_night_service),
):
    rows = await service.admin_bookings_for_table(night_table_id, current_user)
    return [
        NightTableAdminBookingRead(
            id=b.id,
            user_id=b.user_id,
            display_name=u.full_name or u.email,
            status=b.status,
            paid=b.paid,
        )
        for b, u in rows
    ]


@router.post(
    "/admin/tables/{night_table_id}/payments",
    response_model=NightTableRead,
    response_model_exclude_none=True,
)
async def update_night_table_payments(
    night_table_id: UUID,
    data: NightTableCloseRequest,
    current_user: User = Depends(require_admin),
    service: NightService = Depends(get_night_service),
):
    table = await service.update_table_payments(night_table_id, current_user, data)
    system = None
    if table.game_system_id:
        system = await service._get_game_system(table.game_system_id)
    occ = (
        await service._get_occurrence(table.occurrence_id)
        if table.occurrence_id
        else None
    )
    return await _to_night_table_read(
        service,
        table,
        game_system=system,
        occ=occ,
        current_user=current_user,
    )


@router.post(
    "/admin/tables/{night_table_id}/status",
    response_model=NightTableRead,
    response_model_exclude_none=True,
)
async def admin_set_night_table_status(
    night_table_id: UUID,
    data: NightTableAdminStatusRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_admin),
    service: NightService = Depends(get_night_service),
):
    table = await service.admin_set_table_status(
        night_table_id, current_user, data.status
    )
    _dispatch_night_emails(background_tasks, service)
    system = None
    if table.game_system_id:
        system = await service._get_game_system(table.game_system_id)
    occ = (
        await service._get_occurrence(table.occurrence_id)
        if table.occurrence_id
        else None
    )
    return await _to_night_table_read(
        service,
        table,
        game_system=system,
        occ=occ,
        current_user=current_user,
    )


@router.post(
    "/admin/tables/{night_table_id}/close",
    response_model=NightTableRead,
    response_model_exclude_none=True,
)
async def close_night_table(
    night_table_id: UUID,
    data: NightTableCloseRequest,
    current_user: User = Depends(require_admin),
    service: NightService = Depends(get_night_service),
):
    table = await service.close_table(night_table_id, current_user, data)
    system = None
    if table.game_system_id:
        system = await service._get_game_system(table.game_system_id)
    occ = (
        await service._get_occurrence(table.occurrence_id)
        if table.occurrence_id
        else None
    )
    return await _to_night_table_read(
        service,
        table,
        game_system=system,
        occ=occ,
        current_user=current_user,
    )


# --- Player bookings ---------------------------------------------------------------

@router.post(
    "/admin/bookings/{booking_id}/remove",
    response_model=NightBookingRead,
)
async def admin_remove_booking(
    booking_id: UUID,
    current_user: User = Depends(require_admin),
    service: NightService = Depends(get_night_service),
):
    booking = await service.admin_remove_booking(booking_id, current_user)
    return NightBookingRead.model_validate(booking)


@router.get("/my-bookings", response_model=List[MyNightBookingRead])
async def list_my_night_bookings(
    current_user: User = Depends(get_current_active_user),
    service: NightService = Depends(get_night_service),
):
    rows = await service.list_my_bookings(current_user)
    return [MyNightBookingRead(**row) for row in rows]


@router.post(
    "/tables/{night_table_id}/bookings",
    response_model=NightBookingRead,
    status_code=201,
)
async def book_night_table(
    night_table_id: UUID,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_active_user),
    service: NightService = Depends(get_night_service),
):
    booking = await service.book_table(night_table_id, current_user)
    _dispatch_night_emails(background_tasks, service)
    return booking


@router.post(
    "/bookings/{booking_id}/cancel",
    response_model=NightBookingRead,
)
async def cancel_night_booking(
    booking_id: UUID,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_active_user),
    service: NightService = Depends(get_night_service),
):
    booking = await service.cancel_booking(booking_id, current_user)
    _dispatch_night_emails(background_tasks, service)
    return booking


@router.get("/me/pending-co-gm-invites", response_model=List[NightTableCoGmInviteRead])
async def list_my_pending_co_gm_invites(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    from app.services.night.co_gm_service import NightCoGmService

    return await NightCoGmService(db).list_pending_invites_for_user(current_user.id)


@router.post(
    "/tables/{night_table_id}/co-gms",
    response_model=NightTableCoGmInviteRead,
    status_code=201,
)
async def invite_co_gm(
    night_table_id: UUID,
    data: NightTableCoGmInviteCreate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
    service: NightService = Depends(get_night_service),
):
    table = await service._get_night_table(night_table_id)
    from app.services.night.co_gm_service import NightCoGmService

    invite = await NightCoGmService(db).invite(table, current_user, data.user_id)
    await db.commit()
    return invite


@router.post(
    "/tables/{night_table_id}/co-gms/{user_id}/accept",
    response_model=NightTableCoGmRead,
)
async def accept_co_gm_invite(
    night_table_id: UUID,
    user_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
    service: NightService = Depends(get_night_service),
):
    if user_id != current_user.id:
        raise HTTPException(status_code=403, detail="You can only accept your own invite")
    table = await service._get_night_table(night_table_id)
    from app.services.night.co_gm_service import NightCoGmService

    result = await NightCoGmService(db).accept(table, current_user)
    await db.commit()
    return result


@router.post("/tables/{night_table_id}/co-gms/{user_id}/decline", status_code=204)
async def decline_co_gm_invite(
    night_table_id: UUID,
    user_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
    service: NightService = Depends(get_night_service),
):
    if user_id != current_user.id:
        raise HTTPException(status_code=403, detail="You can only decline your own invite")
    table = await service._get_night_table(night_table_id)
    from app.services.night.co_gm_service import NightCoGmService

    await NightCoGmService(db).decline(table, current_user)
    await db.commit()


@router.delete("/tables/{night_table_id}/co-gms/{user_id}", status_code=204)
async def remove_co_gm(
    night_table_id: UUID,
    user_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
    service: NightService = Depends(get_night_service),
):
    table = await service._get_night_table(night_table_id)
    from app.services.night.co_gm_service import NightCoGmService

    await NightCoGmService(db).remove(table, current_user, user_id)
    await db.commit()


@router.get(
    "/tables/{night_table_id}/discussion",
    response_model=SessionDiscussionRead,
)
async def get_session_discussion(
    night_table_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
    service: NightService = Depends(get_night_service),
):
    table = await service._get_night_table(night_table_id)
    from app.services.night.discussion_service import SessionDiscussionService

    return await SessionDiscussionService(db).get_thread(table, current_user)


@router.post(
    "/tables/{night_table_id}/discussion/posts",
    response_model=SessionDiscussionPostRead,
    status_code=201,
)
async def post_session_discussion(
    night_table_id: UUID,
    data: SessionDiscussionPostCreate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
    service: NightService = Depends(get_night_service),
):
    table = await service._get_night_table(night_table_id)
    from app.services.night.discussion_service import SessionDiscussionService

    post = await SessionDiscussionService(db).create_post(table, current_user, data)
    await db.commit()
    return post


@router.put(
    "/tables/{night_table_id}/discussion/mute",
    response_model=SessionDiscussionRead,
)
async def mute_session_discussion(
    night_table_id: UUID,
    data: SessionDiscussionMuteUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
    service: NightService = Depends(get_night_service),
):
    table = await service._get_night_table(night_table_id)
    from app.services.night.discussion_service import SessionDiscussionService

    thread = await SessionDiscussionService(db).set_mute(table, current_user, data)
    await db.commit()
    return thread
