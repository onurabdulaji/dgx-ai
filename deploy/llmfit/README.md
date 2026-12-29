# llmfit on DGX Spark

`llmfit` is installed natively on the Spark host so hardware detection sees the host GB10 and unified-memory pool. It recommends and scores models; it does not imply that a model is downloaded or served.

## Interactive TUI

```bash
$HOME/.local/bin/llmfit --tui --no-dashboard
```

Useful keys: `/` search, `R` runtime filter, `f` fit filter, `Enter` details, `h` help, and `q` quit. Do not press `d` unless you intend to start a model download.

## Host API over a Unix socket

Keep the API local to the host and do not bind it to `0.0.0.0`.

```bash
install -d -m 0750 "$HOME/.local/run/llmfit"
"$HOME/.local/bin/llmfit" serve --unix-socket "$HOME/.local/run/llmfit/llmfit.sock"
```

The socket is created with mode `0660`. The backend container runs as UID/GID `10001` and receives the host socket group as a supplementary group. On this Spark, `nvidia` has GID `1000`.

## Backend integration

The Compose backend mounts the socket directory read-only at `/run/llmfit` and uses `httpx2` over UDS. It does not expose the llmfit server on a TCP port.

```bash
LLMFIT_SOCKET_GID="$(id -g)" docker compose config --quiet
LLMFIT_SOCKET_GID="$(id -g)" docker compose up -d --build
```

Keep the native `llmfit serve` process running while the backend is in use. A persistent systemd user service can be added after runtime validation.

Backend routes:

- `GET /api/v1/llmfit/system` — host hardware detected by llmfit.
- `GET /api/v1/llmfit/models?runtime=vllm&min_fit=good&limit=20&max_context=262144` — filtered fit recommendations.
- `GET /api/v1/models` remains the list of models actually loaded by vLLM.

## Interpreting recommendations

Treat llmfit results as hardware-capacity guidance, not an incremental scheduler for the currently running model. On this Spark, with Qwen4 vLLM active, the system endpoint reported about 13.76 GB available RAM, while model records still used 121.69 GB as `memory_available_gb` and returned `Perfect`. Do not infer that an additional model fits alongside the active vLLM process from that fit label. `estimated_tps` is a projection, not a measured benchmark; check `measured_tps` and `installed` before treating results as runtime inventory. llmfit's default context cap is 8192 tokens unless `max_context` is supplied.
