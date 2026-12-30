# Caddy TLS reverse proxy

Caddy is the only public-facing service for the AI UI and model API. It terminates HTTPS with Caddy's internal CA; no public DNS or public certificate service is used. Because no internal DNS exists, clients use local hosts-file entries to resolve the names below to Spark's private addresses. Hostnames provide TLS SNI; direct HTTPS access by IP is not supported by this configuration.

## Client hosts entries

Add the appropriate records to each client device's hosts file:

```text
10.30.247.10 spark-local.dgx-ai.test
100.112.65.44 spark-onur.dgx-ai.test
```

The LAN/VPN name resolves to Spark's company-side address; the Tailscale name resolves to its Tailscale address. Users can keep both entries on the same device and use the URL reachable from their current network.

## User endpoints

- OpenWebUI on company LAN/VPN: `https://spark-local.dgx-ai.test/`
- OpenWebUI over Tailscale: `https://spark-onur.dgx-ai.test/`
- LiteLLM inference API on company LAN/VPN: `https://spark-local.dgx-ai.test:8443/v1`
- LiteLLM inference API over Tailscale: `https://spark-onur.dgx-ai.test:8443/v1`
- Caddy forwards only `/v1` and `/v1/*` on port 8443 to LiteLLM. `/key/*`, `/ui`, and other LiteLLM admin routes are not proxied. LiteLLM virtual keys remain required for inference.
- Backend stays loopback-only at `127.0.0.1:8000` and is not routed through Caddy.
- OpenWebUI and LiteLLM remain on the private Compose network. LiteLLM's `127.0.0.1:4000` host binding remains available for local administration; it is not needed by remote API clients.

## Private CA trust

1. Start Caddy and make one HTTPS request to a hostname above so the internal CA creates the leaf certificates.
2. Export only the public root certificate from Spark:

   ```bash
   docker compose cp caddy:/data/caddy/pki/authorities/local/root.crt /tmp/caddy-root.crt
   ```

3. Share `/tmp/caddy-root.crt` with Onur via the approved chat/file channel. This root certificate is public; never export or share `root.key` or any file under the private-key path.
4. Install the root certificate into the trusted root store on each client device. Some browsers may require adding it to their own trust store as well. Without this trust step, browsers and API clients will warn or reject the TLS connection.

Caddy's CA and certificate state are stored in the `caddy-data` named volume. Preserve this volume and back it up securely. Deleting it changes the CA and invalidates client trust. Never use `docker compose down -v`.

## Deployment and verification

```bash
docker compose config --quiet
docker compose up -d caddy
docker compose ps caddy
docker compose logs --tail=100 caddy
```

Before client hosts files are updated, test from Spark with explicit name-to-IP resolution:

```bash
curl -k -sS -o /dev/null -w 'OpenWebUI HTTP %{http_code}\n' \
  --resolve spark-local.dgx-ai.test:443:10.30.247.10 \
  https://spark-local.dgx-ai.test/

curl -k -sS -o /dev/null -w 'LiteLLM HTTP %{http_code}\n' \
  --resolve spark-local.dgx-ai.test:8443:10.30.247.10 \
  https://spark-local.dgx-ai.test:8443/v1/models
```

The unauthenticated LiteLLM request should return HTTP 401. After the CA root is trusted, verify OpenWebUI and use a Qwen-restricted virtual key for LiteLLM. Do not share API keys or the Caddy CA private key.

Caddy image: `caddy:2.11.9-alpine`, explicitly `linux/arm64`; the official source builds the v2.11.9 ARM64 binary. This is a version tag, not an image digest; digest pinning remains a follow-up.
