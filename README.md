# DGX AI

## Backend

The initial backend is a small FastAPI service packaged as a multi-stage Docker image. The runtime image contains only runtime dependencies and application code, runs as a non-root user, and exposes liveness/readiness checks. API documentation is disabled in the production configuration and enabled when `APP_ENV=development` or `APP_ENV=test`.

### Build and run on the host

```bash
docker compose build backend
docker compose up -d backend
curl --fail http://127.0.0.1:8000/health/live
curl --fail http://127.0.0.1:8000/health/ready
docker compose ps
```

By default, the host port is bound to loopback only. To expose it intentionally on all interfaces, run `BACKEND_BIND=0.0.0.0 docker compose up -d backend` and apply the host's network/firewall policy.

### Run tests in the test build stage

```bash
docker build --target test -f backend/Dockerfile -t dgx-ai-backend-test .
docker run --rm dgx-ai-backend-test
```

### Stop

```bash
docker compose down
```
