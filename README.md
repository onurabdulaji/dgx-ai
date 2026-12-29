# DGX AI

## Backend and local Qwen4 inference

The Compose stack runs a FastAPI backend and a local vLLM service on the private Compose network. The vLLM service has no host-published port; the backend reaches it at `http://vllm:8000`. The backend API is bound to loopback (`127.0.0.1:8000`) by default.

The vLLM image is pinned to the DGX Spark-validated ARM64 digest. It serves the locally cached `Qwen/Qwen4-35B-A3B-FP8` snapshot at revision `96ea0a8503cae69ab63ba4710bce595e50d2998e`; model weights and caches are not stored in this repository. The host must have the HF cache under `~/.cache/huggingface` and the FlashInfer cache under `~/.cache/flashinfer`.

The tested model configuration is text-only, maximum context 262,144 tokens, up to 8 sequences, 8,192 batched tokens, 0.85 GPU-memory budget, NVFP4 KV cache, and MTP with 3 speculative tokens. On DGX Spark, CPU and GPU share unified memory; avoid running other large workloads alongside vLLM. The first startup may spend several minutes compiling kernels. Compose waits for the vLLM `/v1/models` health check before starting the backend.

### Download the pinned model revision (if not already cached)

```bash
hf download Qwen/Qwen4-35B-A3B-FP8 \
  --revision 96ea0a8503cae69ab63ba4710bce595e50d2998e
mkdir -p "$HOME/.cache/flashinfer"
```

### Start and smoke-test the stack on DGX Spark

Stop any standalone vLLM test container that is still using the GPU before starting Compose.

```bash
docker compose config --quiet
docker compose up -d --build
docker compose ps
docker compose logs -f vllm
```

After vLLM is healthy, test through the backend (not directly to vLLM):

```bash
curl --fail http://127.0.0.1:8000/api/v1/models

curl --fail http://127.0.0.1:8000/api/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{
    "model": "Qwen4-35B-A3B-FP8",
    "messages": [{"role": "user", "content": "Reply with exactly: BACKEND_QWEN_OK"}],
    "max_tokens": 32
  }'
```

Stop the stack with `docker compose down`. This does not delete the host model or FlashInfer caches.

The backend currently supports non-streaming chat completions; streaming returns HTTP 501. Tool-call results are passed through, but the backend does not execute tool calls itself. `GET /health/ready` reports backend-process readiness; Compose's vLLM health check gates initial backend startup.

### Run the backend test build

```bash
docker build --target test -f backend/Dockerfile -t dgx-ai-backend-test .
docker run --rm dgx-ai-backend-test
```
