"""
FastAPI application entry point.
"""
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.v1.endpoint import (
    admin,
    auth,
    game,
    media,
    messaging,
    messaging_attention,
    messaging_admin,
    organization,
    gm_credit,
    user,
    night,
    whatsapp_internal,
)
from app.core.database import AsyncSessionLocal
from app.core.migrations import should_migrate_on_startup, upgrade_head
from app.services.gdpr import process_due_account_deletions


async def _gdpr_deletion_worker() -> None:
    while True:
        await asyncio.sleep(3600)
        try:
            async with AsyncSessionLocal() as session:
                await process_due_account_deletions(session)
        except Exception:
            pass


async def _messaging_scheduler_worker() -> None:
    from app.services.messaging.scheduler import (
        purge_old_runs,
        run_due_digests,
        run_due_retries,
    )
    from app.services.night.gm_credit_sweep import award_due_session_credits
    from app.services.night.night_table_image_cleanup import (
        purge_expired_night_table_uploads,
    )
    from app.services.night.discussion_digest_sweep import (
        run_discussion_digest_sweeps,
    )
    from app.services.night.session_close_sweep import reconcile_session_close_status

    while True:
        await asyncio.sleep(60)
        try:
            async with AsyncSessionLocal() as session:
                await run_due_digests(session)
                await run_due_retries(session)
                await purge_old_runs(session)
                await reconcile_session_close_status(session)
                await purge_expired_night_table_uploads(session)
                await award_due_session_credits(session)
                await run_discussion_digest_sweeps(session)
        except Exception:
            pass


def _register_messaging_dispatchers() -> None:
    from app.services.messaging.discord.dispatcher import DiscordDispatcher
    from app.services.messaging.dispatch import register_dispatcher
    from app.services.messaging.telegram.dispatcher import TelegramDispatcher
    from app.services.messaging.whatsapp.dispatcher import WhatsAppDispatcher

    register_dispatcher(DiscordDispatcher())
    register_dispatcher(WhatsAppDispatcher())
    register_dispatcher(TelegramDispatcher())


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Model changes used to leave the dev schema behind until `make db-fixtures`.
    # Apply pending migrations before serving login, and skip test databases.
    if should_migrate_on_startup():
        await asyncio.to_thread(upgrade_head)
    _register_messaging_dispatchers()
    gdpr_task = asyncio.create_task(_gdpr_deletion_worker())
    messaging_task = asyncio.create_task(_messaging_scheduler_worker())
    yield
    for task in (gdpr_task, messaging_task):
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


app = FastAPI(
    title="RPG Nights API",
    version="0.1.0",
    description="Backend for club night and organisation management",
    redirect_slashes=False,
    lifespan=lifespan,
)

app.include_router(
    auth.router,
    prefix="/api/v1/auth",
    tags=["Authentication"],
)
app.include_router(
    organization.router,
    prefix="/api/v1/organizations",
    tags=["Organizations"],
)
app.include_router(
    gm_credit.router,
    prefix="/api/v1/organizations",
    tags=["Organizations", "GM Credits"],
)
app.include_router(
    media.router,
    prefix="/api/v1/media",
    tags=["Media"],
)
app.include_router(
    messaging.router,
    prefix="/api/v1/organizations",
    tags=["Messaging"],
)
app.include_router(
    messaging_attention.router,
    prefix="/api/v1",
    tags=["Messaging"],
)
app.include_router(whatsapp_internal.router)
app.include_router(
    game.router,
    prefix="/api/v1/games",
    tags=["Games"],
)
app.include_router(
    admin.router,
    prefix="/api/v1/admin",
    tags=["Admin"],
)
app.include_router(
    messaging_admin.router,
    prefix="/api/v1/admin/messaging",
    tags=["Admin", "Messaging"],
)
app.include_router(
    user.router,
    prefix="/api/v1/users",
    tags=["Users"],
)
app.include_router(
    night.router,
    prefix="/api/v1/nights",
    tags=["Club Nights"],
)


@app.get("/health")
async def health_check():
    """Health check endpoint for monitoring."""
    return {"status": "ok"}
