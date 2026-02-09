# AXIOM Urban V4.0 - Master Deployment Guide (Oracle Free Tier + Production)

This is the single source of truth for cloning this repo, understanding which files matter for production, and deploying to Oracle Cloud Always Free (Ampere A1).

## What You Deploy (Production Topology)

Production is Docker Compose based and runs the following service graph:

- `postgres` (PostgreSQL 17 + PostGIS, persistent volume)
- `redis` (optional local container in prod; enabled via `--profile local-redis`, or use managed Redis)
- `physics` (gRPC physics engine, SUMO)
- `migrate` (one-shot Alembic migrations)
- `api` (FastAPI)
- `worker` (async job processor)
- `frontend` (built React/Vite static site served by container nginx on `:3000`)
- `nginx` (public ingress on `:80/:443`, routes `/api/v1/*` to API and `/` to frontend)
- Optional monitoring: `prometheus`, `grafana` (present in `docker-compose.prod.yml`)

Ingress behavior:
- `http://<host>/*` redirects to HTTPS (301)
- `https://<host>/api/v1/*` proxies to API
- `https://<host>/<spa-path>` returns the frontend app shell (SPA routing)
- `https://<host>/static/reports/*` is served from the shared reports volume

## Canonical Files (Use These In Production)

Compose:
- `docker-compose.prod.yml`: production compose definition
- `docker-compose.oracle.yml`: Oracle Free Tier override (must be combined with prod compose)

Dockerfiles used by production compose:
- `backend/Dockerfile` (`target: production`)
- `physics/Dockerfile` (`target: production`)
- `frontend/Dockerfile` (`target: production`)
- `nginx/Dockerfile.prod`

Nginx production config:
- `nginx/nginx.prod.conf`
- `nginx/docker-entrypoint.sh`

Env templates:
- `.env.oracle.example`: best starting point for Oracle Always Free
- `.env.example`: general template

Ops scripts:
- `scripts/deploy-oracle.sh`: Oracle Linux 9 bootstrap helper (installs Docker, firewall, optional certbot, then starts compose)
- `scripts/deploy.sh`: production deploy helper (backup, migrations, health checks)
- `scripts/compose_smoke_test.sh`: end-to-end smoke (create job -> poll -> results -> download PDF)

## Files Safe To Ignore For Production

These are not required to deploy or run the production stack:

- Dev/test compose: `docker-compose.yml`, `docker-compose.test.yml`
- Docs archive: `docs/archive/`
- Local envs and caches: `.venv/`, `.pytest_cache/`, `backend/.ruff_cache/`
- Frontend install artifacts: `frontend/node_modules/`
- Large local artifacts: `backup_pre_deploy.sql`, `reports/`, `*.pdf`
- Local reference images: `image*.png`

Never commit secrets:
- `.env` (use templates and keep `.env` local on the VM)

## Oracle Cloud Always Free (Ampere A1) Deployment

### 1. Provision the VM

Recommended target:
- Oracle Cloud Always Free VM: Ampere A1 (ARM), 4 OCPU, 24 GB RAM

OS:
- Oracle Linux 9 (the included `scripts/deploy-oracle.sh` assumes `dnf`)

Oracle networking:
- Open inbound ports in the VCN Security List / NSG:
  - `80/tcp`
  - `443/tcp`

### 2. Install Docker (if you are doing it manually)

If you do not use `scripts/deploy-oracle.sh`, you must install:
- Docker Engine
- Docker Compose plugin

### 3. Upload the Code to the VM

On your local machine, copy `axiom_max/` to the VM (example with `rsync`):

```bash
rsync -avz \
  --exclude .venv \
  --exclude frontend/node_modules \
  --exclude **/.pytest_cache \
  axiom_max/ root@<VM_IP>:/opt/axiom/
```

Result on VM:
- `/opt/axiom/docker-compose.prod.yml` exists
- `/opt/axiom/docker-compose.oracle.yml` exists

### 4. Configure Environment (.env)

On the VM:

```bash
cd /opt/axiom
cp .env.oracle.example .env
```

Minimum required:
- `POSTGRES_PASSWORD` (set a strong secret)

Common production values:
- `CORS_ORIGINS=https://<your-domain>`
- `DOMAIN=<your-domain>`
- `MAPBOX_PUBLIC_TOKEN=<pk.* token>` (optional)

Gemini:
- `GEMINI_API_KEY` is REQUIRED in production (ingestion, orchestration, and report polishing depend on it).
- For key rotation, set `GEMINI_API_KEYS` (comma-separated) in addition to `GEMINI_API_KEY`.
- Ensure `AXIOM_AGENTIC_MODE=1` for production so orchestration runs through Gemini function calling.

Redis (choose one):
- Managed Redis (recommended for scaling): set `PROD_REDIS_URL=redis://...` and do not use the local redis profile.
- Local Redis on the VM: use `--profile local-redis` (no managed Redis required).

### 5. TLS Certificates (Recommended)

The production nginx container will start even without real certs (it generates a self-signed fallback), but browsers will warn.

If you are providing real certs, place them here:
- `nginx/certs/fullchain.pem`
- `nginx/certs/privkey.pem`

### 6. Start the Stack (Oracle Free Tier)

Use the Oracle override with the production compose:

```bash
cd /opt/axiom
docker compose \
  -f docker-compose.prod.yml \
  -f docker-compose.oracle.yml \
  --profile local-redis \
  up -d --build
```

### 7. Validate Health

```bash
curl -k -f https://localhost/api/v1/health/live
curl -k -f https://localhost/api/v1/health
```

If you have a domain and real certs, validate externally:

```bash
curl -f https://<your-domain>/api/v1/health
```

### 8. Run Production Smoke (End-to-End)

The smoke runner supports TLS and compose profiles.

```bash
cd /opt/axiom
COMPOSE_FILE=docker-compose.prod.yml \
COMPOSE_PROFILES=local-redis \
BASE_URL=https://localhost \
CURL_INSECURE=1 \
bash scripts/compose_smoke_test.sh
```

If you have valid TLS, omit `CURL_INSECURE=1`.

## Production Compose (Local Prototype)

To run production compose on a workstation (ports `80/443`):

```bash
cd axiom_max
cp .env.example .env
docker compose -f docker-compose.prod.yml --profile local-redis up -d --build
curl -k -f https://localhost/api/v1/health
```

Note (Windows PowerShell): use `curl.exe` to avoid the `curl` alias to `Invoke-WebRequest`.

## Monitoring (Prometheus/Grafana)

`docker-compose.prod.yml` includes:
- `prometheus` (internal only, port not published)
- `grafana` (internal only, port not published)

If you do not want monitoring on Free Tier:
- Create an override file (example `docker-compose.prod.nomonitor.yml`) that removes or disables those services, then run:
  - `docker compose -f docker-compose.prod.yml -f docker-compose.prod.nomonitor.yml ...`

## Scaling Notes (What Matters)

Scale candidates:
- `worker`: can be replicated to increase throughput (ensure Redis and DB capacity)
- `api`: can be replicated (consider WebSocket behavior and routing)

Do not attempt "compose scaling" for:
- `postgres`: use a managed PostgreSQL or a separate HA setup
- `redis`: use managed Redis for production scale and reliability

## Troubleshooting

Ports `80/443` in use:
- Stop the other service binding them, or change ports in `docker-compose.prod.yml` (not recommended for real production).

TLS cert not picked up by nginx:
- Ensure the filenames are exactly:
  - `nginx/certs/fullchain.pem`
  - `nginx/certs/privkey.pem`

`migrate` exits:
- Expected: `migrate` is a one-shot job and should exit `0`.

Common commands:
- Status: `docker compose -f docker-compose.prod.yml --profile local-redis ps`
- Logs: `docker compose -f docker-compose.prod.yml --profile local-redis logs -f --tail=200`
- Stop: `docker compose -f docker-compose.prod.yml --profile local-redis down --remove-orphans`
