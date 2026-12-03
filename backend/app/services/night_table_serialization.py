"""Resolve night table cover image URLs for API responses."""
from __future__ import annotations

from app.domain.night.entity import GameSystem, NightTable
from app.services.game_system_serialization import resolve_game_system_image_url


def resolve_night_table_image_url(table: NightTable | None) -> str | None:
    if table is None:
        return None
    if table.image_media_id is not None:
        return f"/api/v1/media/{table.image_media_id}/content"
    if table.image_external_url and table.image_external_url.strip():
        return table.image_external_url.strip()
    return None


def resolve_cover_image_url(
    table: NightTable | None,
    game_system: GameSystem | None,
) -> str | None:
    own = resolve_night_table_image_url(table)
    if own:
        return own
    return resolve_game_system_image_url(game_system)