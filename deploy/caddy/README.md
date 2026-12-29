# Caddy TLS reverse proxy

Caddy is the only public-facing service for the AI UI and model API. It terminates HTTPS with Caddy's internal CA; no public DNS or public certificate service is used. The internal CA generates leaf certificates for the Spark IP addresses below.

## User endpoints

- OpenWebUI: `https://10.30.247.10/` on company LAN/VPN, or `https://100.112.65.44/` over Tailscale.
- LiteLLM inference API: `https://10.30.247.10:8443/v1` on company LAN/VPN, or `https://100.112.65.44:8443/v1` over Tailscale.
- Caddy forwards only `/v1` and `/v1/*` on port 8443 to LiteLLM. `/key/*`, `/ui`, and other LiteLLM admin routes are not proxied. LiteLLM virtual keys remain required for inference.
- Backend stays loopback-only at `127.0.0.1:8000` and is not routed through Caddy.
- OpenWebUI and LiteLLM remain on the private Compose network. LiteLLM's `127.0.0.1:4000` host binding remains available for local administration; it is not needed by remote API clients.

## Private CA trust

1. Start Caddy and make one HTTPS request to either OpenWebUI IP so the internal CA is initialized.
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

After the root CA is trusted, verify OpenWebUI at both HTTPS URLs and call LiteLLM `/v1/models` with a Qwen-restricted virtual key. Do not share API keys or the Caddy CA private key.

Caddy image: `caddy:2.11.9-alpine`, explicitly `linux/arm64`; the official source builds the v2.11.9 ARM64 binary. This is a version tag, not an image digest; digest pinning remains a follow-up.
