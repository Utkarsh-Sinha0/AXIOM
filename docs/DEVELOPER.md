# Axiom Urban - Developer Guide

## Prerequisites
- Docker Engine + Docker Compose plugin
- Python 3.12+
- Node.js 20+

## Local Setup
```bash
cp .env.example .env
docker compose -f docker-compose.yml up -d --build
docker compose -f docker-compose.yml ps
```

Health:
```bash
curl -f http://localhost:3080/api/v1/health/live
curl -f http://localhost:3080/api/v1/health
```

Note (Windows PowerShell): use `curl.exe` to avoid the `curl` alias to `Invoke-WebRequest`.

## Service Topology (Dev)
- `postgres`
- `redis`
- `physics`
- `migrate` (one-shot)
- `api`
- `worker`
- `frontend`
- `nginx`

## Development Workflow
1. Create a feature branch.
2. Implement changes.
3. Run targeted tests.
4. Run deployment checks for Docker/ops changes.
5. Update docs when topology/commands change.

## Useful Commands
```bash
# Rebuild selected services
docker compose -f docker-compose.yml build api physics frontend nginx

# Tail logs
docker compose -f docker-compose.yml logs -f --tail=100 api worker physics nginx

# Restart ingress
docker compose -f docker-compose.yml restart nginx
```

Production profile quick checks:
```bash
docker compose -f docker-compose.prod.yml --profile local-redis ps
curl -k -f https://localhost/api/v1/health
```

Production smoke (local TLS):
```bash
COMPOSE_FILE=docker-compose.prod.yml \
COMPOSE_PROFILES=local-redis \
BASE_URL=https://localhost \
CURL_INSECURE=1 \
bash scripts/compose_smoke_test.sh
```

Frontend path behavior through prod ingress:
- `https://localhost/` and `https://localhost/301` should both return app HTML.
- `http://localhost/*` should return 301 to HTTPS.

## Testing
```bash
pytest backend/tests/deployment -q
pytest backend/tests/smoke/test_startup.py -q
docker compose -f docker-compose.test.yml run --rm api-test python -m pytest -q /app/backend/tests
```

## Architecture and Deployment References
- Architecture: `docs/ARCHITECTURE.md`
- Deployment: `docs/DEPLOYMENT.md`
- Oracle Cloud: `ORACLE_CLOUD_DEPLOYMENT_GUIDE.md`
- Testing: `docs/TESTING.md`
