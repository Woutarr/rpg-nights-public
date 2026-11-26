"""
FastAPI application entry point.
"""
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.v1.endpoint import admin, auth, game, organization, user, night
from app.core.database import AsyncSessionLocal
from app.services.gdpr import process_due_account_deletions


async def _gdpr_deletion_worker() -> None:
    while True:
        await asyncio.sleep(3600)
        try:
            async with AsyncSessionLocal() as session:
                await process_due_account_deletions(session)
        except Exception:
            pass


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = asyncio.create_task(_gdpr_deletion_worker())
    yield
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


app = FastAPI(
    title="Structura Ludis API",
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