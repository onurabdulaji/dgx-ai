import json

import httpx2
from fastapi.testclient import TestClient

from app.main import create_app


def test_lists_models_from_vllm() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        assert request.method == "GET"
        assert request.url.path == "/v1/models"
        return httpx2.Response(200, json={"data": [{"id": "test-model"}], "object": "list"})

    app = create_app(transport=httpx2.MockTransport(handler))
    with TestClient(app) as client:
        response = client.get("/api/v1/models")

    assert response.status_code == 200
    assert response.json()["data"][0]["id"] == "test-model"


def test_proxies_non_streaming_chat_completion() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        assert request.method == "POST"
        assert request.url.path == "/v1/chat/completions"
        body = json.loads(request.content)
        assert body["model"] == "sample-model"
        assert body["temperature"] == 0.2
        return httpx2.Response(
            200,
            json={"id": "completion-1", "choices": [{"message": {"content": "test"}}]},
        )

    app = create_app(transport=httpx2.MockTransport(handler))
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/chat/completions",
            json={
                "model": "sample-model",
                "messages": [{"role": "user", "content": "hello"}],
                "temperature": 0.2,
            },
        )

    assert response.status_code == 200
    assert response.json()["choices"][0]["message"]["content"] == "test"


def test_returns_service_unavailable_when_vllm_cannot_be_reached() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("not reachable", request=request)

    app = create_app(transport=httpx2.MockTransport(handler))
    with TestClient(app) as client:
        response = client.get("/api/v1/models")

    assert response.status_code == 503
    assert response.json() == {"detail": "Inference service unavailable"}


def test_rejects_streaming_until_implemented() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise AssertionError("upstream must not be called for unsupported streaming")

    app = create_app(transport=httpx2.MockTransport(handler))
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/chat/completions",
            json={"model": "sample-model", "messages": [{"role": "user", "content": "hi"}], "stream": True},
        )

    assert response.status_code == 501
