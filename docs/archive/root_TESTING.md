# Axiom Urban - Test Execution Guide

## Fast Deployment-Focused Checks
```bash
pytest backend/tests/deployment/test_docker_config.py -q
pytest backend/tests/deployment/test_deploy_scripts.py -q
pytest backend/tests/deployment/test_monitoring.py -q
pytest backend/tests/deployment/test_compose_topology.py -q
pytest backend/tests/deployment/test_nginx_prod_routing.py -q
pytest backend/tests/smoke/test_startup.py -q
```

## Compose Test Runtime
```bash
docker compose -f docker-compose.test.yml config -q
docker compose -f docker-compose.test.yml run --rm api-test python -m pytest -q /app/backend/tests
```

Proto drift inside test container:
```bash
docker compose -f docker-compose.test.yml run --rm api-test python -m pytest -q /app/backend/tests/deployment/test_proto_drift.py
```

## Manual Smoke Through Ingress
```bash
docker compose -f docker-compose.yml up -d --build
curl -f http://localhost:3080/api/v1/health/live
curl -f http://localhost:3080/api/v1/health
bash scripts/compose_smoke_test.sh
```

## Production Ingress Validation
```bash
docker compose -f docker-compose.prod.yml --profile local-redis up -d
curl -i http://localhost/301
curl -k -f https://localhost/
curl -k -f https://localhost/301
curl -k -f https://localhost/api/v1/health
```

## Cleanup
```bash
docker compose -f docker-compose.yml down --remove-orphans
docker compose -f docker-compose.test.yml down --remove-orphans
```

## Notes
- `docker-compose.test.yml` uses project name `axiom-test` for isolation.
- Dev/runtime services use Dockerfile `target: production` explicitly.
- `api-test` uses Dockerfile `target: test`.
