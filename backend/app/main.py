"""HTTP entrypoint for the DGX AI backend."""

import os
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator

import httpx2
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from app.vllm_client import VllmClient, VllmTimeout, VllmUnavailable, VllmUpstreamError


APP_ENV = os.getenv("APP_ENV", "production").strip().lower()
ENABLE_API_DOCS = APP_ENV in {"development", "test"}
router = APIRouter()


class ChatCompletionRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    model: str = Field(min_length=1)
    messages: list[dict[str, Any]] = Field(min_length=1)
    stream: bool = False


def get_vllm_client(request: Request) -> VllmClient:
    return request.app.state.vllm_client


@router.get("/health/live", include_in_schema=False)
def live() -> dict[str, str]:
    """Report that the process is alive."""
    return {"status": "ok"}


@router.get("/health/ready", include_in_schema=False)
def ready() -> dict[str, str]:
    """Report backend readiness; inference availability is reported per request."""
    return {"status": "ok"}


@router.get("/api/v1/models")
async def list_models(
    client: VllmClient = Depends(get_vllm_client),
) -> dict[str, Any]:
    """List models currently loaded by the configured vLLM service."""
    try:
        return await client.list_models()
    except (VllmTimeout, VllmUnavailable, VllmUpstreamError) as exc:
        _raise_service_error(exc)


@router.post("/api/v1/chat/completions")
async def chat_completions(
    payload: ChatCompletionRequest,
    client: VllmClient = Depends(get_vllm_client),
) -> dict[str, Any]:
    """Proxy a non-streaming OpenAI-compatible chat completion to vLLM."""
    if payload.stream:
        raise HTTPException(status_code=501, detail="Streaming is not implemented")

    try:
        return await client.chat_completions(payload.model_dump(exclude_none=True))
    except (VllmTimeout, VllmUnavailable, VllmUpstreamError) as exc:
        _raise_service_error(exc)


def _raise_service_error(exc: Exception) -> None:
    if isinstance(exc, VllmTimeout):
        raise HTTPException(status_code=504, detail="Inference service timed out") from exc
    if isinstance(exc, VllmUnavailable):
        raise HTTPException(status_code=503, detail="Inference service unavailable") from exc
    raise HTTPException(status_code=502, detail="Inference service returned an invalid response") from exc


def create_app(transport: Any | None = None) -> FastAPI:
    """Build the app; transport injection keeps upstream tests model-free."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        base_url = os.getenv("VLLM_BASE_URL", "http://vllm:8000").strip().rstrip("/")
        api_key = os.getenv("VLLM_API_KEY", "").strip()
        request_timeout = float(os.getenv("VLLM_REQUEST_TIMEOUT_SECONDS", "120"))
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else None

        async with httpx2.AsyncClient(
            base_url=base_url,
            headers=headers,
            timeout=httpx2.Timeout(request_timeout, connect=5.0),
            transport=transport,
            trust_env=False,
        ) as client:
            app.state.vllm_client = VllmClient(client)
            yield

    application = FastAPI(
        title="DGX AI Backend",
        version="0.2.0",
        docs_url="/docs" if ENABLE_API_DOCS else None,
        redoc_url=None,
        openapi_url="/openapi.json" if ENABLE_API_DOCS else None,
        lifespan=lifespan,
    )
    application.include_router(router)
    return application


app = create_app()
