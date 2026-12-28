# vLLM on DGX Spark

## Installed runtime

The pinned official vLLM OpenAI image was pulled and validated on `spark-033c` (Linux `aarch64`, NVIDIA GB10):

- Image: `vllm/vllm-openai@sha256:9007d5ec6d68eaa46ce396b0c69fa260e970a7ac16be78e89d74c07ebba42fea`
- vLLM: `0.36.0`
- PyTorch: `2.14.0+cu132`
- `torch.cuda.is_available()`: `True`
- GPU detected in container: `NVIDIA GB10`

The digest identifies the Linux ARM64 image manifest. The smoke test used an ephemeral container; no vLLM API server or persistent container is running. No model was downloaded or selected.

## Repeat the no-model image/GPU smoke test

Run on the DGX Spark host:

```bash
IMAGE='vllm/vllm-openai@sha256:9007d5ec6d68eaa46ce396b0c69fa260e970a7ac16be78e89d74c07ebba42fea'

docker pull "$IMAGE"

docker run --rm --gpus all --entrypoint python3 "$IMAGE" -c \
'import torch, vllm; print("vLLM:", vllm.__version__); print("PyTorch:", torch.__version__); print("CUDA available:", torch.cuda.is_available()); print("GPU:", torch.cuda.get_device_name(0) if torch.cuda.is_available() else "unavailable")'
```

This validates the pinned image, Python package import, and container GPU access only. It does not test model loading, inference, API readiness, or performance.

## Backend integration

The backend now has model-agnostic routes:

- `GET /api/v1/models` proxies vLLM's `GET /v1/models`.
- `POST /api/v1/chat/completions` proxies non-streaming chat completions. The caller supplies `model` and `messages`; no model ID is hard-coded.

Configure `VLLM_BASE_URL` to the vLLM service URL reachable from the backend container (default: `http://vllm:8000`). `VLLM_API_KEY` is optional and must be supplied through the runtime environment or a secret manager, never committed. `VLLM_REQUEST_TIMEOUT_SECONDS` defaults to 120. Connection failures return HTTP 503, request timeouts return 504, and invalid/upstream failures return 502. Streaming is explicitly not implemented.

The model-free stage does not run a vLLM server. Backend route tests must use a mocked upstream and do not constitute an inference test. Backend readiness currently reports process readiness and does not claim that inference is available. The default Compose file does not yet define a vLLM service; do not start inference routes until one is configured with a model.

## Operational boundaries

- Do not add model weights or credentials to this repository.
- Do not expose the vLLM API on a host/network port as part of this stage.
- Keep the image digest pinned until a deliberate, validated upgrade.
- When a model is selected, add the vLLM service, persistent cache/weights handling, startup/readiness checks, resource bounds, and backend-to-vLLM network validation as separate changes.
