import httpx2
from fastapi.testclient import TestClient

from app.main import create_app


def test_returns_system_from_llmfit() -> None:
    expected = {
        "node": {"name": "spark-033c", "os": "linux"},
        "system": {"gpu_name": "NVIDIA GB10", "unified_memory": True},
    }

    def handler(request: httpx2.Request) -> httpx2.Response:
        assert request.method == "GET"
        assert request.url.path == "/api/v1/system"
        return httpx2.Response(200, json=expected)

    app = create_app(llmfit_transport=httpx2.MockTransport(handler))
    with TestClient(app) as client:
        response = client.get("/api/v1/llmfit/system")

    assert response.status_code == 200
    assert response.json() == expected


def test_lists_llmfit_models_with_validated_filters() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        assert request.method == "GET"
        assert request.url.path == "/api/v1/models"
        assert request.url.params["runtime"] == "vllm"
        assert request.url.params["min_fit"] == "good"
        assert request.url.params["max_context"] == "262144"
        assert request.url.params["limit"] == "5"
        return httpx2.Response(200, json={"models": [{"name": "example", "installed": False}]})

    app = create_app(llmfit_transport=httpx2.MockTransport(handler))
    with TestClient(app) as client:
        response = client.get(
            "/api/v1/llmfit/models",
            params={"runtime": "vllm", "min_fit": "good", "max_context": 262144, "limit": 5},
        )

    assert response.status_code == 200
    assert response.json()["models"][0]["installed"] is False


def test_rejects_invalid_llmfit_filters() -> None:
    app = create_app(llmfit_transport=httpx2.MockTransport(lambda request: httpx2.Response(200, json={})))
    with TestClient(app) as client:
        response = client.get("/api/v1/llmfit/models", params={"runtime": "not-a-runtime"})

    assert response.status_code == 422


def test_returns_service_unavailable_when_llmfit_is_not_configured(monkeypatch) -> None:
    monkeypatch.delenv("LLMFIT_SOCKET_PATH", raising=False)
    app = create_app()
    with TestClient(app) as client:
        response = client.get("/api/v1/llmfit/system")

    assert response.status_code == 503
    assert response.json() == {"detail": "llmfit service is not configured"}


def test_returns_service_unavailable_when_llmfit_cannot_be_reached() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("not reachable", request=request)

    app = create_app(llmfit_transport=httpx2.MockTransport(handler))
    with TestClient(app) as client:
        response = client.get("/api/v1/llmfit/system")

    assert response.status_code == 503
    assert response.json() == {"detail": "llmfit service unavailable"}
