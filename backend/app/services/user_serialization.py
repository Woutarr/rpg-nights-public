"""Serialize users for API responses."""
from app.domain.user.entity import User
from app.domain.user.schemas import UserRead
from app.services.user_avatar import avatar_url_for_user


def user_to_read(user: User) -> UserRead:
    data = UserRead.model_validate(user)
    return data.model_copy(update={"avatar_url": avatar_url_for_user(user)})