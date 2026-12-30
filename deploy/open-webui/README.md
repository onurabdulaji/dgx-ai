# OpenWebUI

OpenWebUI is the human-facing UI. It connects privately to LiteLLM at `http://litellm:4000/v1` inside the Compose network. User browsers access it only through Caddy HTTPS; the OpenWebUI container has no host-published port.

## Security and access

- OpenWebUI image: `ghcr.io/open-webui/open-webui:v0.14.3`, targeting `linux/arm64`. It is a version tag, not a content-addressed digest.
- With no internal DNS, clients need hosts-file entries from `deploy/caddy/README.md` and the Caddy root certificate installed.
- OpenWebUI URLs: `https://spark-lan.dgx-ai.test/` from company LAN/VPN and `https://spark-tailnet.dgx-ai.test/` over Tailscale.
- CORS allows only those exact HTTPS origins. Do not add `*`.
- OpenWebUI authentication is enabled. The first account in a fresh data volume becomes admin; new users default to pending.
- LiteLLM is the only model gateway. OpenWebUI uses a dedicated virtual key restricted to Qwen. The UI service key is shared by upstream requests, so LiteLLM accounting does not distinguish individual OpenWebUI users.
- Keep the LiteLLM master key, Caddy CA private key, model weights and all credentials out of GitHub and chat.

## First-start embedding model

The first OpenWebUI startup fetched the default `sentence-transformers/all-MiniLM-L6-v2` embedding model from Hugging Face and cached it in `open-webui-data`. Embedding inference runs locally; this is not cloud LLM inference, but startup made external model-asset requests. Strict zero-egress deployments should pre-stage or replace this model before relying on RAG.

For Caddy setup, client hosts entries, CA trust installation, service validation, and public root-certificate export, see [Caddy TLS reverse proxy](../caddy/README.md).