# DGX AI

## Architecture

The DGX Spark Compose stack runs a local Qwen4 model in vLLM, a CPU-only FastAPI backend, and a LiteLLM API gateway for multiple model clients. vLLM remains private on the Compose network. Client model requests should enter through LiteLLM, which authenticates separate per-user API keys and forwards requests to vLLM. The backend remains responsible for platform APIs and llmfit integration; its host port is loopback-only by default.

PostgreSQL is a local persistent dependency for LiteLLM virtual keys and usage metadata. All services are on-prem; this project does not require a cloud model provider. LiteLLM's host port is loopback-only by default. Remote access requires an explicit private-interface bind and host firewall rules for the local VPN/Tailscale networks; never expose it to the public internet.

See [LiteLLM gateway operations](deploy/litellm/README.md) for secrets, user keys, network exposure, privacy, and smoke tests.

## DGX Spark model and resources

The vLLM image is pinned to the DGX Spark-validated ARM64 digest. It serves the locally cached `Qwen/Qwen4-35B-A3B-FP8` snapshot at revision `96ea0a8503cae69ab63ba4710bce595e50d2998e`; model weights and caches are not stored in this repository. The host must have the Hugging Face cache under `~/.cache/huggingface` and FlashInfer cache under `~/.cache/flashinfer`.

The current Compose serving profile is text-only, maximum context 262,144 tokens, up to 8 sequences, 8,192 batched tokens, `gpu-memory-utilization=0.70`, NVFP4 KV cache, and MTP with 2 speculative tokens. CPU and GPU share unified memory on DGX Spark; avoid competing large workloads. First startup may spend several minutes compiling kernels. Compose waits for the vLLM `/v1/models` health check before starting dependent services.

## Spark deployment and validation

On Spark, create an untracked `.env` from `.env.example`, generate independent secrets, and review [the LiteLLM deployment notes](deploy/litellm/README.md) before starting. Never put secrets, model weights, or caches in Git.

```bash
docker compose config --quiet
docker compose up -d --build
docker compose ps
docker compose logs -f vllm litellm
```

Run the documented LiteLLM smoke test after vLLM becomes healthy. Verify llmfit through the backend if its native host Unix socket server is running. Bring down temporary test containers with `docker compose down`; do not use `-v` because the PostgreSQL volume is persistent.

The backend supports non-streaming chat at its own loopback-only API; streaming there returns HTTP 501. Model clients use LiteLLM directly, so test supported streaming/tool behavior against the actual clients and Qwen profile. LiteLLM does not add model capabilities absent from the text-only vLLM configuration.

## Backend tests

```bash
docker build --target test -f backend/Dockerfile -t dgx-ai-backend-test .
docker run --rm dgx-ai-backend-test
```
