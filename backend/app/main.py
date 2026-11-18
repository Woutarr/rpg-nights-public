"""
FastAPI application entry point.
"""
from fastapi import FastAPI

from app.api.v1.endpoint import admin, auth, game, organization, user, night

app = FastAPI(
    title="Structura Ludis API",
    version="0.1.0",
    description="Backend for club night and organisation management",
    redirect_slashes=False,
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