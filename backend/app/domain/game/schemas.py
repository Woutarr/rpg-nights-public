"""
Game domain schemas (DTOs).

Pydantic models for GameCategory and Game.
"""
from datetime import datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.domain.shared.entity import GameComplexity

I18nField = Optional[dict[str, str]]


class GameCategoryBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    slug: str = Field(..., min_length=1, max_length=50, pattern=r"^[a-z0-9-]+$")


class GameCategoryCreate(GameCategoryBase):
    name_i18n: I18nField = None


class GameCategoryUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    slug: Optional[str] = Field(None, min_length=1, max_length=50, pattern=r"^[a-z0-9-]+$")
    name_i18n: I18nField = None


class GameCategoryRead(GameCategoryBase):
    id: UUID
    name_i18n: I18nField = None

    model_config = ConfigDict(from_attributes=True)


class GameBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    publisher: Optional[str] = Field(None, max_length=255)
    description: Optional[str] = None
    complexity: GameComplexity = Field(default=GameComplexity.INTERMEDIATE)
    min_players: int = Field(..., ge=1, le=100)
    max_players: int = Field(..., ge=1, le=100)

    @model_validator(mode="after")
    def validate_players(self):
        if self.min_players > self.max_players:
            raise ValueError("min_players cannot exceed max_players")
        return self


class GameCreate(GameBase):
    category_id: UUID
    external_provider_id: Optional[str] = Field(None, max_length=100)


class GameRead(GameBase):
    id: UUID
    category_id: UUID
    external_provider_id: Optional[str] = None
    external_provider: Optional[str] = None
    external_url: Optional[str] = None
    cover_image_url: Optional[str] = None
    themes: Optional[List[str]] = None
    last_synced_at: Optional[datetime] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)