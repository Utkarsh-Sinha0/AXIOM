# Axiom Urban - Production Quick Reference

## Required Files
- `.env` (from `.env.example`)
- `docker-compose.prod.yml`
- nginx certs (if terminating TLS in nginx)

## Core Commands
### Bring Up
```bash
docker compose -f docker-compose.prod.yml --profile local-redis up -d --build
docker compose -f docker-compose.prod.yml --profile local-redis ps
```

### Health
```bash
curl -k -f https://localhost/api/v1/health/live
curl -k -f https://localhost/api/v1/health
```

### Logs
```bash
docker compose -f docker-compose.prod.yml --profile local-redis logs -f --tail=100
```

### Monitoring Snapshot
```bash
bash scripts/monitor.sh
bash scripts/monitor.sh --alert
```

## Service Expectations
- Long-running: `postgres`, `physics`, `api`, `worker`, `frontend`, `nginx`
- One-shot: `migrate` must finish with exit code `0`
- Optional profile/local service: `redis` in prod when using `--profile local-redis`
- Optional managed Redis override: set `PROD_REDIS_URL` in `.env`
- Optional monitoring: `prometheus`, `grafana`
- Production compose enables `ENGINE_STRICT_MODE=true` for `api` and `worker` to block fallback simulation claims.

## Local Redis Profile (Prod Compose)
```bash
docker compose -f docker-compose.prod.yml --profile local-redis up -d
```

## Frontend Routing Notes
- Use `https://localhost/` for local production access.
- `https://localhost/301` is a normal SPA path and should resolve to app HTML.
- `http://localhost/*` redirects to HTTPS by design.

## End-to-End Validation
```bash
bash scripts/compose_smoke_test.sh
```

## Common Recovery
### Restart a service
```bash
docker compose -f docker-compose.prod.yml --profile local-redis restart <service>
```

### Re-run migrations
```bash
./scripts/deploy.sh --migrate
```

### Full redeploy helper
```bash
./scripts/deploy.sh --build
```

## Canonical Docs
- Architecture: `docs/ARCHITECTURE.md`
- Deployment: `docs/DEPLOYMENT.md`
- Oracle Cloud: `ORACLE_CLOUD_DEPLOYMENT_GUIDE.md`
