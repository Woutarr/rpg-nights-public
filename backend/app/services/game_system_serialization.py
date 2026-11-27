"""Game system API read helpers."""
from __future__ import annotations

from app.domain.night.entity import GameSystem
from app.domain.night.schemas import GameSystemRead
from app.services.media_urls import media_content_path


def resolve_game_system_image_url(system: GameSystem | None) -> str | None:
    if system is None:
        return None
    if system.image_media_id:
        return media_content_path(system.image_media_id)
    external = (system.image_external_url or "").strip()
    if external:
        return external
    return None


def game_system_to_read(system: GameSystem) -> GameSystemRead:
    base = GameSystemRead.model_validate(system)
    return base.model_copy(
        update={
            "image_url": resolve_game_system_image_url(system),
            "image_external_url": system.image_external_url,
        }
    )