"""Host-suggested default images for game systems (super-admin review)."""
from __future__ import annotations

import shutil
import uuid
from pathlib import Path
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.domain.media.entity import Media
from app.domain.night.entity import (
    GameSystem,
    GameSystemImageProposal,
    GameSystemImageProposalStatus,
    NightTable,
)
from app.services.game_system_image_service import (
    GAME_SYSTEM_IMAGE_ENTITY_TYPE,
    GAME_SYSTEM_IMAGE_PURPOSE,
    GameSystemImageService,
)
from app.services.organization_icon_service import _extension_for_mime

PROPOSAL_MEDIA_ENTITY_TYPE = "GAME_SYSTEM_IMAGE_PROPOSAL"
PROPOSAL_MEDIA_PURPOSE = "GAME_SYSTEM_IMAGE_PROPOSAL"


def game_system_has_catalog_image(system: GameSystem) -> bool:
    if system.image_media_id is not None:
        return True
    external = (system.image_external_url or "").strip()
    return bool(external)


class GameSystemImageProposalService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._root = Path(settings.MEDIA_ROOT)

    async def maybe_create_from_table(
        self,
        table: NightTable,
        *,
        submitted_by_user_id: UUID,
        suggest_as_default: bool,
    ) -> bool:
        if not suggest_as_default or table.game_system_id is None:
            return False
        system = await self._db.get(GameSystem, table.game_system_id)
        if system is None or game_system_has_catalog_image(system):
            return False

        external = (table.image_external_url or "").strip()
        if table.image_media_id is None and not external:
            return False

        await self._remove_pending_for_user(system.id, submitted_by_user_id)

        proposal = GameSystemImageProposal(
            id=uuid.uuid4(),
            game_system_id=system.id,
            night_table_id=table.id,
            submitted_by_user_id=submitted_by_user_id,
            status=GameSystemImageProposalStatus.PENDING,
        )
        if table.image_media_id is not None:
            media_id = await self._copy_table_media_to_proposal(
                table,
                system.id,
                submitted_by_user_id,
            )
            proposal.image_media_id = media_id
        else:
            proposal.image_external_url = external

        self._db.add(proposal)
        await self._db.flush()
        return True

    async def list_pending_grouped(self) -> dict[UUID, list[GameSystemImageProposal]]:
        result = await self._db.execute(
            select(GameSystemImageProposal)
            .where(
                GameSystemImageProposal.status
                == GameSystemImageProposalStatus.PENDING
            )
            .options(selectinload(GameSystemImageProposal.submitted_by))
            .order_by(GameSystemImageProposal.created_at.desc())
        )
        grouped: dict[UUID, list[GameSystemImageProposal]] = {}
        for row in result.scalars().all():
            grouped.setdefault(row.game_system_id, []).append(row)
        return grouped

    async def accept(self, proposal_id: UUID) -> GameSystem:
        proposal = await self._get_pending(proposal_id)
        system = await self._db.get(GameSystem, proposal.game_system_id)
        if system is None:
            raise HTTPException(status_code=404, detail="Game system not found")
        if game_system_has_catalog_image(system):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Game system already has a catalog image",
            )

        img_svc = GameSystemImageService(self._db)
        if proposal.image_media_id is not None:
            await self._promote_proposal_media_to_system(system, proposal)
        elif proposal.image_external_url:
            await img_svc.set_external_url(system, proposal.image_external_url)
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Proposal has no image",
            )

        proposal.status = GameSystemImageProposalStatus.ACCEPTED
        await self._remove_other_pending(system.id, keep_id=proposal.id)
        await self._db.flush()
        await self._db.refresh(system)
        return system

    async def dismiss(self, proposal_id: UUID) -> None:
        proposal = await self._get_pending(proposal_id)
        await self._delete_proposal_media(proposal)
        await self._db.delete(proposal)
        await self._db.flush()

    async def merge_on_game_system_merge(
        self, source: GameSystem, target: GameSystem
    ) -> None:
        if game_system_has_catalog_image(target):
            proposals = (
                await self._db.execute(
                    select(GameSystemImageProposal).where(
                        GameSystemImageProposal.game_system_id == source.id
                    )
                )
            ).scalars().all()
            for proposal in proposals:
                await self._delete_proposal_media(proposal)
                await self._db.delete(proposal)
            return

        await self._db.execute(
            update(GameSystemImageProposal)
            .where(GameSystemImageProposal.game_system_id == source.id)
            .values(game_system_id=target.id)
        )

    async def _get_pending(self, proposal_id: UUID) -> GameSystemImageProposal:
        result = await self._db.execute(
            select(GameSystemImageProposal).where(
                GameSystemImageProposal.id == proposal_id,
                GameSystemImageProposal.status
                == GameSystemImageProposalStatus.PENDING,
            )
        )
        proposal = result.scalar_one_or_none()
        if proposal is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Image proposal not found",
            )
        return proposal

    async def _remove_pending_for_user(
        self, game_system_id: UUID, submitted_by_user_id: UUID
    ) -> None:
        result = await self._db.execute(
            select(GameSystemImageProposal).where(
                GameSystemImageProposal.game_system_id == game_system_id,
                GameSystemImageProposal.submitted_by_user_id == submitted_by_user_id,
                GameSystemImageProposal.status
                == GameSystemImageProposalStatus.PENDING,
            )
        )
        for proposal in result.scalars().all():
            await self._delete_proposal_media(proposal)
            await self._db.delete(proposal)
        await self._db.flush()

    async def _remove_other_pending(
        self, game_system_id: UUID, *, keep_id: UUID
    ) -> None:
        result = await self._db.execute(
            select(GameSystemImageProposal).where(
                GameSystemImageProposal.game_system_id == game_system_id,
                GameSystemImageProposal.status
                == GameSystemImageProposalStatus.PENDING,
                GameSystemImageProposal.id != keep_id,
            )
        )
        for proposal in result.scalars().all():
            await self._delete_proposal_media(proposal)
            await self._db.delete(proposal)

    async def _copy_table_media_to_proposal(
        self,
        table: NightTable,
        game_system_id: UUID,
        uploaded_by_user_id: UUID,
    ) -> UUID:
        if table.image_media_id is None:
            raise ValueError("table has no uploaded cover")
        result = await self._db.execute(
            select(Media).where(Media.id == table.image_media_id)
        )
        source_media = result.scalar_one()
        src_path = self._root / source_media.storage_key
        if not src_path.is_file():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Table cover file is missing",
            )

        media_id = uuid.uuid4()
        ext = _extension_for_mime(source_media.mime_type)
        rel_path = (
            Path("game-systems")
            / str(game_system_id)
            / "proposals"
            / f"{media_id}{ext}"
        )
        abs_path = self._root / rel_path
        abs_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src_path, abs_path)

        media = Media(
            id=media_id,
            uploaded_by_user_id=uploaded_by_user_id,
            entity_type=PROPOSAL_MEDIA_ENTITY_TYPE,
            entity_id=game_system_id,
            storage_key=str(rel_path),
            file_name=source_media.file_name,
            mime_type=source_media.mime_type,
            file_size=source_media.file_size,
            purpose=PROPOSAL_MEDIA_PURPOSE,
        )
        self._db.add(media)
        await self._db.flush()
        return media_id

    async def _promote_proposal_media_to_system(
        self, system: GameSystem, proposal: GameSystemImageProposal
    ) -> None:
        if proposal.image_media_id is None:
            return
        result = await self._db.execute(
            select(Media).where(Media.id == proposal.image_media_id)
        )
        media = result.scalar_one_or_none()
        if media is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Proposal media is missing",
            )

        img_svc = GameSystemImageService(self._db)
        await img_svc._remove_image_media(system, delete_files=True)

        ext = Path(media.storage_key).suffix
        new_rel = Path("game-systems") / str(system.id) / f"{media.id}{ext}"
        new_abs = self._root / new_rel
        new_abs.parent.mkdir(parents=True, exist_ok=True)
        old_abs = self._root / media.storage_key
        if old_abs.is_file():
            shutil.move(str(old_abs), str(new_abs))
        else:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Proposal media file is missing",
            )

        media.storage_key = str(new_rel)
        media.entity_type = GAME_SYSTEM_IMAGE_ENTITY_TYPE
        media.entity_id = system.id
        media.purpose = GAME_SYSTEM_IMAGE_PURPOSE

        system.image_media_id = media.id
        system.image_external_url = None
        proposal.image_media_id = None
        await self._db.flush()

    async def _delete_proposal_media(self, proposal: GameSystemImageProposal) -> None:
        if proposal.image_media_id is None:
            return
        result = await self._db.execute(
            select(Media).where(Media.id == proposal.image_media_id)
        )
        media = result.scalar_one_or_none()
        if media:
            path = self._root / media.storage_key
            if path.is_file():
                path.unlink(missing_ok=True)
            await self._db.delete(media)
        proposal.image_media_id = None