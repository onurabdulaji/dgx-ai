"""Async client for the local llmfit node API."""

from typing import Any

import httpx2


class LlmfitUnavailable(Exception):
    """The configured llmfit service could not be reached."""


class LlmfitTimeout(Exception):
    """The llmfit service did not respond before the configured timeout."""


class LlmfitUpstreamError(Exception):
    """The llmfit service returned an invalid or unsuccessful response."""


class LlmfitClient:
    def __init__(self, client: httpx2.AsyncClient) -> None:
        self._client = client

    async def system(self) -> dict[str, Any]:
        return await self._request("GET", "/api/v1/system")

    async def list_models(self, params: dict[str, str | int]) -> dict[str, Any]:
        return await self._request("GET", "/api/v1/models", params=params)

    async def _request(
        self,
        method: str,
        path: str,
        params: dict[str, str | int] | None = None,
    ) -> dict[str, Any]:
        try:
            response = await self._client.request(method, path, params=params)
            response.raise_for_status()
        except httpx2.TimeoutException as exc:
            raise LlmfitTimeout from exc
        except httpx2.HTTPStatusError as exc:
            raise LlmfitUpstreamError from exc
        except httpx2.RequestError as exc:
            raise LlmfitUnavailable from exc

        try:
            result = response.json()
        except ValueError as exc:
            raise LlmfitUpstreamError from exc

        if not isinstance(result, dict):
            raise LlmfitUpstreamError
        return result
