"""Small async client for the vLLM OpenAI-compatible API."""

from typing import Any

import httpx2


class VllmUnavailable(Exception):
    """The configured inference service could not be reached."""


class VllmTimeout(Exception):
    """The inference service did not respond before the configured timeout."""


class VllmUpstreamError(Exception):
    """The inference service returned an invalid or unsuccessful response."""


class VllmClient:
    def __init__(self, client: httpx2.AsyncClient) -> None:
        self._client = client

    async def list_models(self) -> dict[str, Any]:
        return await self._request("GET", "/v1/models")

    async def chat_completions(self, payload: dict[str, Any]) -> dict[str, Any]:
        return await self._request("POST", "/v1/chat/completions", payload)

    async def _request(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        try:
            response = await self._client.request(method, path, json=payload)
            response.raise_for_status()
        except httpx2.TimeoutException as exc:
            raise VllmTimeout from exc
        except httpx2.HTTPStatusError as exc:
            raise VllmUpstreamError from exc
        except httpx2.RequestError as exc:
            raise VllmUnavailable from exc

        try:
            result = response.json()
        except ValueError as exc:
            raise VllmUpstreamError from exc

        if not isinstance(result, dict):
            raise VllmUpstreamError
        return result
