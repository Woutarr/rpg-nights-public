"""Internal API for the WhatsApp Baileys sidecar (not in OpenAPI)."""
from __future__ import annotations

from typing import Any, List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.infrastructure.messaging_repository import MessagingRepository
from app.services.messaging.whatsapp_attention import handle_whatsapp_sidecar_event
from app.services.messaging.whatsapp_auth_store import WhatsappAuthStore

router = APIRouter(include_in_schema=False)


def verify_whatsapp_internal_token(
    x_internal_token: str = Header(..., alias="X-Internal-Token"),
) -> None:
    if x_internal_token != settings.WHATSAPP_INTERNAL_TOKEN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid internal token",
        )


class WhatsappCredsBody(BaseModel):
    creds: Optional[dict[str, Any]] = None


class WhatsappKeyBody(BaseModel):
    category: str
    key_id: str
    # Baileys stores objects and strings; null means "delete this key".
    value: Optional[Any]


class WhatsappEventBody(BaseModel):
    event: str


class LinkedOrgsRead(BaseModel):
    organization_ids: List[str]


class WhatsappKeysRead(BaseModel):
    keys: List[dict[str, Any]]


@router.get(
    "/internal/whatsapp/linked-orgs",
    response_model=LinkedOrgsRead,
    dependencies=[Depends(verify_whatsapp_internal_token)],
)
async def list_linked_whatsapp_orgs(db: AsyncSession = Depends(get_db)):
    repo = MessagingRepository(db)
    ids = await repo.list_whatsapp_linked_organization_ids()
    return LinkedOrgsRead(organization_ids=[str(i) for i in ids])


@router.get(
    "/internal/whatsapp/{organization_id}/creds",
    dependencies=[Depends(verify_whatsapp_internal_token)],
)
async def get_whatsapp_creds(
    organization_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    store = WhatsappAuthStore(db)
    creds = await store.get_creds(organization_id)
    return {"creds": creds}


@router.put(
    "/internal/whatsapp/{organization_id}/creds",
    dependencies=[Depends(verify_whatsapp_internal_token)],
)
async def put_whatsapp_creds(
    organization_id: UUID,
    body: WhatsappCredsBody,
    db: AsyncSession = Depends(get_db),
):
    store = WhatsappAuthStore(db)
    await store.set_creds(organization_id, body.creds)
    await db.commit()
    return {"ok": True}


@router.get(
    "/internal/whatsapp/{organization_id}/keys",
    response_model=WhatsappKeysRead,
    dependencies=[Depends(verify_whatsapp_internal_token)],
)
async def get_whatsapp_keys(
    organization_id: UUID,
    category: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    store = WhatsappAuthStore(db)
    keys = await store.list_keys(organization_id, category=category)
    return WhatsappKeysRead(keys=keys)


@router.put(
    "/internal/whatsapp/{organization_id}/keys",
    dependencies=[Depends(verify_whatsapp_internal_token)],
)
async def put_whatsapp_key(
    organization_id: UUID,
    body: WhatsappKeyBody,
    db: AsyncSession = Depends(get_db),
):
    store = WhatsappAuthStore(db)
    await store.set_key(
        organization_id, body.category, body.key_id, body.value
    )
    await db.commit()
    return {"ok": True}


@router.delete(
    "/internal/whatsapp/{organization_id}/keys",
    dependencies=[Depends(verify_whatsapp_internal_token)],
)
async def delete_whatsapp_keys(
    organization_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    store = WhatsappAuthStore(db)
    await store.clear_keys(organization_id)
    await db.commit()
    return {"ok": True}


@router.post(
    "/internal/whatsapp/{organization_id}/events",
    dependencies=[Depends(verify_whatsapp_internal_token)],
)
async def post_whatsapp_event(
    organization_id: UUID,
    body: WhatsappEventBody,
    db: AsyncSession = Depends(get_db),
):
    await handle_whatsapp_sidecar_event(db, organization_id, body.event)
    return {"ok": True}