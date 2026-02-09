# Axiom Urban - Oracle Cloud Deployment Guide

## Scope
This guide documents the current Docker Compose deployment shape for running Axiom Urban on an Oracle Cloud VM.

## Recommended VM Baseline
- Ubuntu 22.04/24.04
- ARM instance with sufficient RAM/CPU for `api`, `worker`, and `physics`
- Public ingress only on `80/443` (plus restricted `22`)

## 1) Host Preparation
```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl gnupg lsb-release git

sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu \
$(. /etc/os-release && echo $VERSION_CODENAME) stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo usermod -aG docker $USER
```

Re-login after user/group change.

## 2) Project Setup
```bash
git clone <repo-url> axiom_max
cd axiom_max
cp .env.example .env
```

Set required values in `.env`:
- `POSTGRES_PASSWORD`
- `GEMINI_API_KEY`
- `REDIS_PASSWORD` (if using local redis profile defaults)
- `PROD_REDIS_URL` (optional; set only for managed Redis override)
- domain/TLS settings as needed

## 3) Deploy
```bash
docker compose -f docker-compose.prod.yml --profile local-redis up -d --build
docker compose -f docker-compose.prod.yml --profile local-redis ps
```

## 4) Verify
```bash
curl -k -f https://localhost/api/v1/health/live
curl -k -f https://localhost/api/v1/health
bash scripts/compose_smoke_test.sh
```

Routing note:
- `https://localhost/<spa-path>` (for example `/301`) should resolve to frontend app shell.
- HTTP traffic redirects to HTTPS.

## 5) Service Expectations
- `migrate` is one-shot and should exit `0`.
- `api` and `worker` depend on successful migration.
- `physics` must be healthy before API/worker processing is stable.
- `nginx` is the ingress service.
- Strict-mode guardrails are enabled in production compose (`ENGINE_STRICT_MODE=true`) for deterministic real-engine behavior.

## 6) Operations
```bash
./scripts/deploy.sh --build
./scripts/deploy.sh --migrate
bash scripts/monitor.sh --alert
docker compose -f docker-compose.prod.yml --profile local-redis logs -f --tail=100
```

## 7) Security Checklist
- Restrict SSH ingress CIDR.
- Expose only `80/443` publicly.
- Keep DB/Redis private (do not publish ports externally).
- Rotate secrets in `.env` and keep it out of source control.

## Canonical References
- `docs/ARCHITECTURE.md`
- `docs/DEPLOYMENT.md`
- `PRODUCTION_QUICK_REFERENCE.md`
