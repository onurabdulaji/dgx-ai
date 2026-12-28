"""HTTP entrypoint for the DGX AI backend."""

import os

from fastapi import FastAPI


APP_ENV = os.getenv("APP_ENV", "production").strip().lower()
ENABLE_API_DOCS = APP_ENV in {"development", "test"}

app = FastAPI(
    title="DGX AI Backend",
    version="0.1.0",
    docs_url="/docs" if ENABLE_API_DOCS else None,
    redoc_url=None,
    openapi_url="/openapi.json" if ENABLE_API_DOCS else None,
)


@app.get("/health/live", include_in_schema=False)
def live() -> dict[str, str]:
    """Report that the process is alive."""
    return {"status": "ok"}


@app.get("/health/ready", include_in_schema=False)
def ready() -> dict[str, str]:
    """Report readiness; external dependency checks can be added with those dependencies."""
    return {"status": "ok"}
