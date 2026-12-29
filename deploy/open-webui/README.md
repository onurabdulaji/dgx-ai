# OpenWebUI

OpenWebUI is the human-facing UI. It connects to LiteLLM over the private Compose network at `http://litellm:4000/v1`; it must not call vLLM directly. vLLM and PostgreSQL remain unpublished to host networks.

## Image and access boundary

- Image: `ghcr.io/open-webui/open-webui:v0.14.3`, explicitly targeting `linux/arm64`. The upstream v0.14.3 Docker workflow builds both `linux/arm64` and `linux/amd64`.
- The image uses an explicit release tag, not a content-addressed digest. Onur approved proceeding with v0.14.3; digest pinning can be added after the upstream registry metadata is verifiable.
- The host port defaults to loopback only: `127.0.0.1:3000`. Do not change `OPENWEBUI_BIND` to a wider bind until the host firewall and LAN/VPN/Tailscale access policy are explicitly validated. The current Spark host has UFW inactive and nftables input policy accepting by default; do not treat network reachability as restricted by UFW.
- CORS is restricted by default to the exact workstation origin used by the SSH tunnel: `http://127.0.0.1:3001`. Set `OPENWEBUI_CORS_ALLOW_ORIGIN` to a semicolon-separated list of exact origins if the browser uses other approved URLs; never set `*` for production.
- OpenWebUI authentication is enabled. The first account created in a fresh instance becomes the administrator; new users default to `pending`. Keep `ENABLE_OPENAI_API_PASSTHROUGH` disabled.

## Secrets and first startup

1. On Spark, merge the new OpenWebUI variables from `.env.example` into the existing untracked `.env`; do not overwrite the current LiteLLM values. Keep `.env` mode `600` and never commit or share its values.
2. Generate a stable random `OPENWEBUI_SECRET_KEY` and keep it unchanged across restarts. Set `OPENWEBUI_LITELLM_API_KEY` to a dedicated LiteLLM virtual key restricted to `Qwen4-35B-A3B-FP8`; do not use the LiteLLM master key. Store both only in `.env`.
3. Configure these values before the first OpenWebUI startup. OpenWebUI persists connection/configuration values in its data volume; later changes may need to be made in its admin UI. Do not delete the data volume to apply configuration changes.
4. Validate without printing the resolved environment, then start only when Onur is ready to deploy:

   ```bash
   docker compose config --quiet
   docker compose up -d open-webui
   docker compose ps open-webui
   docker compose logs --tail=100 open-webui
   ```

5. For initial setup from a workstation, keep a client-initiated SSH tunnel open:

   ```bash
   ssh -N -L 3001:127.0.0.1:3000 nvidia@100.112.65.44
   ```

   Then browse to `http://127.0.0.1:3001`. The same tunnel can use the approved Spark SSH target `nvidia@10.30.247.10` when connected to the company network/VPN. These are SSH host addresses, not application URLs.

On first startup, OpenWebUI downloaded its default embedding model (`sentence-transformers/all-MiniLM-L6-v2`) from Hugging Face and cached it in the OpenWebUI data volume. Embedding inference runs locally; this is not cloud LLM inference, but initial startup did require external model-asset requests. If the platform requires zero runtime egress, replace or pre-stage this embedding model before relying on RAG.

OpenWebUI users authenticate to the UI, while its centrally configured LiteLLM service key is shared by upstream requests. LiteLLM usage/key accounting therefore identifies the OpenWebUI service key rather than each UI user; per-user LiteLLM attribution/quotas are not provided by this connection model. Keep individual LiteLLM keys for direct API clients and manage UI user/model access in OpenWebUI.