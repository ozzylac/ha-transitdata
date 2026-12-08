from __future__ import annotations

from typing import Any

import aiohttp

from .const import DEFAULT_BASE_URL


class TransitDataError(Exception):
    """Generic API error."""


class TransitDataAuthError(TransitDataError):
    """Missing or invalid API key."""


class TransitDataClient:
    def __init__(self, session: aiohttp.ClientSession, api_key: str, base_url: str = DEFAULT_BASE_URL) -> None:
        self._session = session
        self._api_key = api_key
        self._base = base_url.rstrip("/")

    async def _get(self, path: str, params: dict[str, str] | None = None, auth: bool = True) -> Any:
        headers = {"X-Api-Key": self._api_key} if auth else {}
        try:
            async with self._session.get(
                f"{self._base}{path}", params=params, headers=headers, timeout=aiohttp.ClientTimeout(total=30)
            ) as resp:
                body = await resp.json(content_type=None)
                if resp.status == 401:
                    raise TransitDataAuthError(body.get("error", "invalid_api_key"))
                if resp.status >= 400:
                    raise TransitDataError(body.get("error", f"HTTP {resp.status}"))
                return body
        except aiohttp.ClientError as err:
            raise TransitDataError(str(err)) from err

    async def countries(self) -> list[dict[str, Any]]:
        data = await self._get("/api/countries", auth=False)
        return data.get("countries", [])

    async def search(self, network: str, mode: str, query: str) -> list[dict[str, Any]]:
        data = await self._get(f"/api/{network}/{mode}/search", {"q": query})
        return data.get("stations", [])

    async def departures(self, network: str, mode: str, station: str) -> dict[str, Any]:
        return await self._get(f"/api/{network}/{mode}/departures", {"station": station})
