# Development Environment Setup

## Quick Start
```powershell
cd "e:\AXIOM MAX\axiom_max"
.\setup-dev-env.ps1
.\activate-dev-env.ps1
```

This initializes isolated local environments and installs dependencies for backend, physics, and frontend.

## What Gets Created
- `.venv-backend/`
- `.venv-physics/`
- `frontend/node_modules/`
- `.env` (from `.env.example` if missing)

## Docker Runtime (Optional)
Start the full stack with compose:
```bash
docker compose -f docker-compose.yml up -d --build
docker compose -f docker-compose.yml ps
```

Health checks:
```bash
curl -f http://localhost:3080/api/v1/health/live
curl -f http://localhost:3080/api/v1/health
```

Production-like local run (TLS ingress + local redis profile):
```bash
docker compose -f docker-compose.prod.yml --profile local-redis up -d --build
curl -k -f https://localhost/api/v1/health/live
```

## Local Services (without Docker)
- Backend: `cd backend && uvicorn app.main:app --reload`
- Physics: `cd physics && python -m app.server`
- Frontend: `cd frontend && npm run dev`

## Troubleshooting
- If scripts are blocked: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`
- If port conflicts occur: stop existing processes/containers, then restart.
- If dependencies drift: rerun `setup-dev-env.ps1 -Force`.

## Related Documentation
- Architecture: `docs/ARCHITECTURE.md`
- Developer Guide: `docs/DEVELOPER.md`
- Deployment Guide: `docs/DEPLOYMENT.md`
- Testing Guide: `docs/TESTING.md`
