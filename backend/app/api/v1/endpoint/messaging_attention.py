"""Cross-org messaging attention list for banners."""
from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps.auth import get_current_active_user
from app.api.deps.permissions import require_org_platform_admin
from app.core.database import get_db
from app.domain.messaging.schemas import MessagingAttentionItem
from app.domain.user.entity import User
from app.services.messaging.whatsapp_attention import list_attention_for_user

router = APIRouter()


@router.get("/messaging/attention", response_model=List[MessagingAttentionItem])
async def list_messaging_attention(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_org_platform_admin),
):
    items = await list_attention_for_user(db, current_user)
    return [MessagingAttentionItem.model_validate(i) for i in items]