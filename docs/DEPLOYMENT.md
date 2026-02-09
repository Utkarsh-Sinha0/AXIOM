# Axiom Urban - Deployment Guide

## Current Stack (Canonical)
Axiom Urban deploys as the following service graph:
- `postgres`
- `redis` (profile-scoped in prod; enabled by default in deploy scripts via `--profile local-redis`)
- `physics`
- `migrate` (one-shot)
- `api`
- `worker`
- `frontend`
- `nginx`
- Optional monitoring in prod compose: `prometheus`, `grafana`

The authoritative topology is in `docker-compose.yml` and `docker-compose.prod.yml`.

## Development Compose
### Start
```bash
docker compose -f docker-compose.yml up -d --build
docker compose -f docker-compose.yml ps
```

### Validate Health
```bash
curl -f http://localhost:3080/api/v1/health/live
curl -f http://localhost:3080/api/v1/health
```
Note (Windows PowerShell): use `curl.exe` to avoid the `curl` alias to `Invoke-WebRequest`.

### Smoke Test
```bash
bash scripts/compose_smoke_test.sh
```

### Stop/Cleanup
```bash
docker compose -f docker-compose.yml down --remove-orphans
```

## Production Compose
### Prerequisites
1. Copy env file: `cp .env.example .env`
2. Set required secrets (`POSTGRES_PASSWORD`, `GEMINI_API_KEY`, domain/TLS vars)
3. Optional managed Redis override: set `PROD_REDIS_URL` (otherwise local redis profile default is used).
4. Place certificates under `nginx/certs/` if TLS is terminated by nginx.

### Start
```bash
docker compose -f docker-compose.prod.yml --profile local-redis up -d --build
docker compose -f docker-compose.prod.yml --profile local-redis ps
```

### Health and Status
```bash
curl -k -f https://localhost/api/v1/health/live
curl -k -f https://localhost/api/v1/health
docker compose -f docker-compose.prod.yml --profile local-redis logs -f --tail=100
```
Note (Windows PowerShell): use `curl.exe` (and keep `-k` for self-signed local TLS).

### Production Smoke (Local Prototype)
The smoke runner defaults to `docker-compose.yml`. For prod compose you must also enable the `local-redis` profile (or set `PROD_REDIS_URL` for managed Redis).

```bash
COMPOSE_FILE=docker-compose.prod.yml \
COMPOSE_PROFILES=local-redis \
BASE_URL=https://localhost \
CURL_INSECURE=1 \
bash scripts/compose_smoke_test.sh
```

### Frontend Route Expectations
- `https://localhost/` opens landing.
- Landing `DASHBOARD` action opens `/dashboard`.
- `https://localhost/` returns the frontend app.
- `https://localhost/<spa-path>` (for example `/301`) returns the frontend app shell (not nginx 404).
- `http://localhost/*` redirects to HTTPS.

## Service Behavior Notes
- `migrate` is expected to exit successfully (`0`) and should not be treated as a long-running service.
- `worker` is non-HTTP and does not expose a health endpoint.
- Health payload contract is check-based:
  - `.status`
  - `.checks.database.status`
  - `.checks.redis.status`
  - `.checks.physics_engine.status`

## Built-in Ops Scripts
- Local startup: `scripts/start.sh`
- Smoke flow: `scripts/compose_smoke_test.sh`
- Production deploy helper: `scripts/deploy.sh`
- Monitoring: `scripts/monitor.sh` and `scripts/monitor.ps1`

## Test Compose
The isolated test compose uses project name `axiom-test` and keeps `api-test` on Dockerfile `target: test`.

```bash
docker compose -f docker-compose.test.yml config -q
docker compose -f docker-compose.test.yml run --rm api-test python -m pytest -q /app/backend/tests
```

## Rollback Basics
1. Verify current health and logs.
2. Retag to known-good images if needed.
3. Redeploy via `docker compose -f docker-compose.prod.yml --profile local-redis up -d`.
4. Re-run health and smoke checks.
