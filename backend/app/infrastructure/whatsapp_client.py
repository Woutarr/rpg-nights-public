"""HTTP client for the WhatsApp Baileys sidecar."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

import httpx

from app.core.config import settings


class WhatsAppSidecarError(Exception):
    """The sidecar rejected or failed the request."""


@dataclass
class WhatsAppSidecarClient:
    transport: Optional[httpx.AsyncBaseTransport] = None
    timeout: float = 60.0
    base_url: str = settings.WHATSAPP_SIDECAR_URL
    token: str = settings.WHATSAPP_INTERNAL_TOKEN

    def _headers(self) -> dict[str, str]:
        return {"X-Internal-Token": self.token, "Content-Type": "application/json"}

    async def _request(
        self,
        method: str,
        path: str,
        *,
        json: Optional[dict[str, Any]] = None,
    ) -> Any:
        url = f"{self.base_url.rstrip('/')}{path}"
        async with httpx.AsyncClient(
            transport=self.transport,
            timeout=self.timeout,
        ) as client:
            response = await client.request(
                method,
                url,
                headers=self._headers(),
                json=json,
            )
        if response.status_code >= 400:
            detail = response.text
            try:
                body = response.json()
                detail = body.get("error") or body.get("detail") or detail
            except Exception:
                pass
            raise WhatsAppSidecarError(detail or f"HTTP {response.status_code}")
        if response.status_code == 204:
            return None
        if not response.content:
            return None
        return response.json()

    async def start_link(
        self,
        organization_id: str,
        *,
        method: str,
        phone: Optional[str] = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {"method": method}
        if phone:
            payload["phone"] = phone
        return await self._request(
            "POST",
            f"/sessions/{organization_id}/link",
            json=payload,
        )

    async def get_session(self, organization_id: str) -> dict[str, Any]:
        return await self._request("GET", f"/sessions/{organization_id}")

    async def list_groups(self, organization_id: str) -> dict[str, Any]:
        return await self._request("GET", f"/sessions/{organization_id}/groups")

    async def send_message(
        self, organization_id: str, *, jid: str, text: str
    ) -> None:
        await self._request(
            "POST",
            f"/sessions/{organization_id}/send",
            json={"jid": jid, "text": text},
        )

    async def logout(self, organization_id: str) -> None:
        await self._request("DELETE", f"/sessions/{organization_id}")