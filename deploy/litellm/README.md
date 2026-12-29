# LiteLLM gateway

LiteLLM is the authenticated OpenAI-compatible entry point for model clients. It connects directly to the private Compose service `vllm:8000`; the existing FastAPI backend remains for llmfit and platform APIs. Do not publish vLLM to the host or let clients bypass the gateway for model requests.

## Secrets and first startup

1. On Spark, copy the tracked template to the ignored local file: `cp .env.example .env`.
2. Replace all three secret placeholders with independent random values. For example, generate a candidate with `openssl rand -hex 32`. The master key must start with `sk-`; the salt key must remain stable after initial use. Do not commit or share `.env`.
3. Keep `LITELLM_BIND=127.0.0.1` for local validation. For remote client access, choose the Spark host's intended VPN/Tailscale interface or use `0.0.0.0` only after applying host firewall rules limited to those private client networks. Do not expose port 4000 to the public internet. The local VPN subnet and peer policy must be verified on Spark before changing the bind.
4. LiteLLM is pinned to `v1.115.1`; PostgreSQL is pinned to `17.12`. Cosign verification is recommended but is not required by Docker Compose. If Cosign is already available in a trusted environment, verify the exact pinned LiteLLM image digest (not a mutable tag):

   ```bash
   cosign verify \
     --certificate-identity 'https://github.com/BerriAI/project-releaser/.github/workflows/release.yml@refs/heads/main' \
     --certificate-oidc-issuer 'https://token.actions.githubusercontent.com' \
     ghcr.io/berriai/litellm@sha256:77a5829661ef3bcf03ba661ce9e59668ceaab6e1d1dc6dc52b14811209c43110
   ```

   A successful check authenticates the image publisher/workflow for that digest. Digest pinning alone ensures the pulled bytes match the configured digest, but does not cryptographically prove who published them. If verification fails, do not pull. If Cosign is unavailable, do not install it solely to run the stack; record that signature verification was skipped and retain the pinned digest. The project changes do not pull any image or model.
5. Validate and start the complete stack only when Onur is ready to deploy:

   ```bash
   docker compose config --quiet
   docker compose up -d --build
   docker compose ps
   docker compose logs --tail=100 postgres litellm
   ```

The LiteLLM container waits for vLLM health. The host must already have the pinned model and caches described in the main README; model weights and host caches are not part of this repository. PostgreSQL data is kept in the named `litellm-postgres-data` volume. `docker compose down` preserves the named volume; do not use `docker compose down -v`.

## User keys and smoke test

The `.env` file is read by Docker Compose, but its variables are not automatically exported to your interactive shell. Load them locally before using the admin key in `curl`; this does not print the values:

```bash
set -a
. ./.env
set +a
```

Use the master key only for administration. Generate a distinct key per user, restrict each key to the configured model, and record the returned user key securely outside GitHub and chat:

```bash
curl --fail-with-body -X POST http://127.0.0.1:4000/key/generate \
  -H "Authorization: Bearer ${LITELLM_MASTER_KEY}" \
  -H 'Content-Type: application/json' \
  -d '{"models":["Qwen4-35B-A3B-FP8"],"metadata":{"user":"USER_NAME"}}'
```

Use the returned key with any compatible client configured for base URL `http://<spark-private-address>:4000/v1` and model `Qwen4-35B-A3B-FP8`. Streaming behavior must be verified with the actual clients during Spark validation; the existing backend's HTTP 501 for streaming does not apply to direct LiteLLM-to-vLLM requests.

```bash
curl --fail-with-body http://127.0.0.1:4000/v1/chat/completions \
  -H "Authorization: Bearer ${USER_API_KEY}" \
  -H 'Content-Type: application/json' \
  -d '{"model":"Qwen4-35B-A3B-FP8","messages":[{"role":"user","content":"Reply exactly: LITELLM_QWEN_OK"}],"max_tokens":256}'
```

There are no per-user RPM/TPM quotas initially. A single LiteLLM deployment limit of 8 parallel requests is configured to match the vLLM engine's current maximum of 8 sequences; validate contention on Spark before changing it. Retries are disabled to avoid automatic duplicate load.

## Privacy and security

Prompt/response message logging is disabled. LiteLLM can retain operational spend/usage metadata for up to 7 days. This is usage accounting, not a real cloud bill for the local model. Docker stdout logs are bounded by rotation settings in Compose.

Keep the gateway reachable only from approved private networks. Review LiteLLM security advisories before every version change. Do not enable custom-code guardrails or unused MCP/pass-through features in this deployment. Rotate individual user keys when needed; rotating the salt key after database use can make stored encrypted values unreadable.
