"""HTTP entrypoint for the DGX AI backend."""

import os
from contextlib import AsyncExitStack, asynccontextmanager
from typing import Any, AsyncIterator, Literal

import httpx2
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from app.llmfit_client import (
    LlmfitClient,
    LlmfitTimeout,
    LlmfitUnavailable,
    LlmfitUpstreamError,
)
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


def get_llmfit_client(request: Request) -> LlmfitClient:
    client = request.app.state.llmfit_client
    if client is None:
        raise HTTPException(status_code=503, detail="llmfit service is not configured")
    return client


@router.get("/health/live", include_in_schema=False)
def live() -> dict[str, str]:
    """Report that the process is alive."""
    return {"status": "ok"}


@router.get("/health/ready", include_in_schema=False)
def ready() -> dict[str, str]:
    """Report backend readiness; upstream availability is reported per request."""
    return {"status": "ok"}


@router.get("/api/v1/models")
async def list_models(
    client: VllmClient = Depends(get_vllm_client),
) -> dict[str, Any]:
    """List models currently loaded by the configured vLLM service."""
    try:
        return await client.list_models()
    except (VllmTimeout, VllmUnavailable, VllmUpstreamError) as exc:
        _raise_vllm_service_error(exc)


@router.get("/api/v1/llmfit/system")
async def llmfit_system(
    client: LlmfitClient = Depends(get_llmfit_client),
) -> dict[str, Any]:
    """Return host hardware detected by the local llmfit service."""
    try:
        return await client.system()
    except (LlmfitTimeout, LlmfitUnavailable, LlmfitUpstreamError) as exc:
        _raise_llmfit_service_error(exc)


@router.get("/api/v1/llmfit/models")
async def list_llmfit_models(
    limit: int = Query(default=20, ge=1, le=100),
    runtime: Literal["any", "mlx", "llamacpp", "vllm", "bitnetcpp"] | None = None,
    min_fit: Literal["perfect", "good", "marginal", "too_tight"] | None = None,
    use_case: Literal["general", "coding", "reasoning", "chat", "multimodal", "embedding"] | None = None,
    search: str | None = Query(default=None, min_length=1, max_length=200),
    max_context: int | None = Query(default=None, ge=1, le=1_048_576),
    client: LlmfitClient = Depends(get_llmfit_client),
) -> dict[str, Any]:
    """List llmfit hardware-fit recommendations, separate from loaded vLLM models."""
    params: dict[str, str | int] = {"limit": limit}
    for key, value in {
        "runtime": runtime,
        "min_fit": min_fit,
        "use_case": use_case,
        "search": search,
        "max_context": max_context,
    }.items():
        if value is not None:
            params[key] = value

    try:
        return await client.list_models(params)
    except (LlmfitTimeout, LlmfitUnavailable, LlmfitUpstreamError) as exc:
        _raise_llmfit_service_error(exc)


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
        _raise_vllm_service_error(exc)


def _raise_vllm_service_error(exc: Exception) -> None:
    if isinstance(exc, VllmTimeout):
        raise HTTPException(status_code=504, detail="Inference service timed out") from exc
    if isinstance(exc, VllmUnavailable):
        raise HTTPException(status_code=503, detail="Inference service unavailable") from exc
    raise HTTPException(status_code=502, detail="Inference service returned an invalid response") from exc


def _raise_llmfit_service_error(exc: Exception) -> None:
    if isinstance(exc, LlmfitTimeout):
        raise HTTPException(status_code=504, detail="llmfit service timed out") from exc
    if isinstance(exc, LlmfitUnavailable):
        raise HTTPException(status_code=503, detail="llmfit service unavailable") from exc
    raise HTTPException(status_code=502, detail="llmfit service returned an invalid response") from exc


def create_app(
    transport: Any | None = None,
    llmfit_transport: Any | None = None,
) -> FastAPI:
    """Build the app; transport injection keeps upstream tests model-free."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        base_url = os.getenv("VLLM_BASE_URL", "http://vllm:8000").strip().rstrip("/")
        api_key = os.getenv("VLLM_API_KEY", "").strip()
        request_timeout = float(os.getenv("VLLM_REQUEST_TIMEOUT_SECONDS", "120"))
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else None
        llmfit_socket_path = os.getenv("LLMFIT_SOCKET_PATH", "").strip()
        llmfit_timeout = float(os.getenv("LLMFIT_REQUEST_TIMEOUT_SECONDS", "10"))

        async with AsyncExitStack() as stack:
            vllm_http = await stack.enter_async_context(
                httpx2.AsyncClient(
                    base_url=base_url,
                    headers=headers,
                    timeout=httpx2.Timeout(request_timeout, connect=5.0),
                    transport=transport,
                    trust_env=False,
                )
            )
            app.state.vllm_client = VllmClient(vllm_http)

            llmfit_client = None
            if llmfit_transport is not None or llmfit_socket_path:
                uds_transport = llmfit_transport
                if uds_transport is None:
                    uds_transport = httpx2.AsyncHTTPTransport(uds=llmfit_socket_path)
                llmfit_http = await stack.enter_async_context(
                    httpx2.AsyncClient(
                        base_url="http://llmfit",
                        timeout=httpx2.Timeout(llmfit_timeout, connect=2.0),
                        transport=uds_transport,
                        trust_env=False,
                    )
                )
                llmfit_client = LlmfitClient(llmfit_http)
            app.state.llmfit_client = llmfit_client
            yield

    application = FastAPI(
        title="DGX AI Backend",
        version="0.3.0",
        docs_url="/docs" if ENABLE_API_DOCS else None,
        redoc_url=None,
        openapi_url="/openapi.json" if ENABLE_API_DOCS else None,
        lifespan=lifespan,
    )
    application.include_router(router)
    return application


app = create_app()
