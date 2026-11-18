"""
Game domain entities.

Contains: GameCategory, Game
"""
from datetime import datetime
from typing import List, Optional
import uuid

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.domain.shared.entity import Base, TimestampMixin, GameComplexity


class GameCategory(Base):
    """Category of game (RPG, Board Game, Card Game, LARP, etc.)."""
    __tablename__ = "game_categories"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(100))
    slug: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    name_i18n: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)

    games: Mapped[List["Game"]] = relationship(back_populates="category")


class Game(Base, TimestampMixin):
    """A game in the catalogue (manual entry; external sync fields retained for data)."""
    __tablename__ = "games"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    category_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("game_categories.id", ondelete="RESTRICT")
    )
    title: Mapped[str] = mapped_column(String(255))
    external_provider_id: Mapped[Optional[str]] = mapped_column(
        String(100), nullable=True, index=True
    )
    external_provider: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    external_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    cover_image_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    themes: Mapped[Optional[List[str]]] = mapped_column(ARRAY(String), nullable=True)
    last_synced_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    publisher: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    complexity: Mapped[GameComplexity] = mapped_column(String(20))
    min_players: Mapped[int] = mapped_column(Integer)
    max_players: Mapped[int] = mapped_column(Integer)

    category: Mapped["GameCategory"] = relationship(back_populates="games")