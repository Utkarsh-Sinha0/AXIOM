# Axiom Urban - Testing Documentation

## Scope
This document covers runtime, deployment, and compose-level validation for the current Axiom Urban stack.

## Deployment Contract Tests
```bash
pytest backend/tests/deployment/test_docker_config.py -q
pytest backend/tests/deployment/test_deploy_scripts.py -q
pytest backend/tests/deployment/test_monitoring.py -q
pytest backend/tests/deployment/test_proto_drift.py -q
pytest backend/tests/deployment/test_compose_topology.py -q
pytest backend/tests/deployment/test_nginx_prod_routing.py -q
```

## Runtime Smoke Tests
```bash
pytest backend/tests/smoke/test_startup.py -q
```

## Test Compose Validation
```bash
docker compose -f docker-compose.test.yml config -q
docker compose -f docker-compose.test.yml run --rm api-test python -m pytest -q /app/backend/tests
```

## Dev Compose Smoke Flow
```bash
docker compose -f docker-compose.yml up -d --build
curl -f http://localhost:3080/api/v1/health/live
curl -f http://localhost:3080/api/v1/health
bash scripts/compose_smoke_test.sh
```

Note (Windows PowerShell): `curl` is commonly aliased to `Invoke-WebRequest`. Use `curl.exe` if running these health checks directly in PowerShell.

## Prod Compose Smoke Flow (Local TLS)
```bash
docker compose -f docker-compose.prod.yml --profile local-redis up -d --build
COMPOSE_FILE=docker-compose.prod.yml \
COMPOSE_PROFILES=local-redis \
BASE_URL=https://localhost \
CURL_INSECURE=1 \
bash scripts/compose_smoke_test.sh
```

## Prod Ingress Behavior Checks
```bash
docker compose -f docker-compose.prod.yml --profile local-redis up -d
curl -i http://localhost/301
curl -k -f https://localhost/
curl -k -f https://localhost/301
curl -k -f https://localhost/api/v1/health/live
```

## Expected Behavior Assertions
- Dev compose launches runtime servers, not pytest commands, for `api` and `physics`.
- `migrate` exits successfully as one-shot init.
- Health checks are stable after clean `down -> up`.
- Monitoring scripts run on Bash and PowerShell with ASCII-safe output.
- Smoke flow verifies create/poll/results/PDF endpoints.

## Cleanup
```bash
docker compose -f docker-compose.yml down --remove-orphans
docker compose -f docker-compose.test.yml down --remove-orphans
```
