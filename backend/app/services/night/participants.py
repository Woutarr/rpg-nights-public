"""Night table roster participant DTOs."""
from app.domain.night.schemas import NightTableParticipantRead, NightTablePlayerRead
from app.domain.user.entity import User
from app.services.user_avatar import avatar_url_for_user


def participant_from_user(user: User) -> NightTableParticipantRead:
    return NightTableParticipantRead(
        user_id=user.id,
        display_name=user.full_name or user.email,
        avatar_url=avatar_url_for_user(user),
    )


def player_from_user(user: User) -> NightTablePlayerRead:
    return NightTablePlayerRead(
        user_id=user.id,
        display_name=user.full_name or user.email,
        avatar_url=avatar_url_for_user(user),
    )