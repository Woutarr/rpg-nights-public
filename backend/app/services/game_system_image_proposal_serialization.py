"""Serialize game system image proposals for admin APIs."""
from __future__ import annotations

from app.domain.night.entity import GameSystemImageProposal
from app.domain.night.schemas import GameSystemImageProposalRead
from app.services.media_urls import media_content_path


def resolve_proposal_image_url(proposal: GameSystemImageProposal) -> str | None:
    if proposal.image_media_id:
        return media_content_path(proposal.image_media_id)
    external = (proposal.image_external_url or "").strip()
    if external:
        return external
    return None


def proposal_to_read(proposal: GameSystemImageProposal) -> GameSystemImageProposalRead:
    submitter = proposal.submitted_by
    display = (submitter.full_name or "").strip() if submitter else ""
    if not display and submitter:
        display = submitter.email
    if not display:
        display = "Unknown"
    return GameSystemImageProposalRead(
        id=proposal.id,
        image_url=resolve_proposal_image_url(proposal),
        submitted_by_user_id=proposal.submitted_by_user_id,
        submitted_by_display_name=display,
        night_table_id=proposal.night_table_id,
        created_at=proposal.created_at,
    )