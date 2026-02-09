# Repo Audit Report (Atomic)

Date: 2026-02-09  
Repo root: `axiom_max/`

## Executive Summary

This repo is moving toward a Docker-first, deterministic stack, but there are still a few high-impact "broken windows" that will bite reliability and production hygiene if left unfixed:

- Some runtime features rely on optional Python deps that were not consistently declared/installed (example: `jwt` usage without an explicit `PyJWT` requirement).
- Large artifacts and environment-specific files exist in the workspace and/or docs archive (risk of accidental commit, slow builds, confusing onboarding).
- "Application layer" vs "services" layer duplication exists as compatibility shims; it works, but complicates maintenance and searchability.
- RAG tooling and data include hard-coded absolute Windows drive paths and a large `chunks.jsonl` artifact living under `backend/app/`.

## Broken Windows (Observed)

- Missing `git` in the environment:
  - Impacts: cannot do clean diffs/commits; encourages ad-hoc file copies.
  - Recommendation: install Git for Windows, ensure `git --version` works in the same shell used for Docker and scripts.

- Secrets hygiene:
  - `.env` exists in the workspace and should be treated as sensitive.
  - `.gitignore` includes `.env`, but ensure it is not tracked historically.
  - Policy: rotate any keys that were ever committed or pasted in chat logs; keep `.env.example` as the only reference file.

- Frontend `node_modules` present on disk (`frontend/node_modules/**`):
  - Impact: huge directory, slow scans, confusing platform-specific binaries/shims.
  - Recommendation: remove from repo history if present; enforce container/CI installs (`npm ci`) and keep it ignored.

- Large artifacts in repo root (examples seen in the workspace):
  - `backup_pre_deploy.sql` (tens of MB)
  - image files (`image.png`, etc.)
  - Recommendation: move to an explicit `artifacts/` folder that is ignored, or store externally (S3/GCS) with a scripted fetch.

- Absolute Windows paths in code and tooling:
  - RAG scripts use hard-coded `d:\...` paths:
    - `backend/app/rag/chunker.py`
    - `backend/app/rag/indexer.py`
  - RAG dataset includes Windows-path strings inside `backend/app/rag/chunks.jsonl`
  - Impact: breaks portability and makes container behavior non-obvious.
  - Recommendation: move these scripts under `scripts/` and parameterize paths via env vars or repo-relative paths.

- Dependency declaration drift:
  - `backend/app/middleware/auth.py` imports `jwt` (PyJWT), but the dependency was not consistently present in local envs.
  - Recommendation: treat dependencies as contract: ensure everything imported by runtime code is in `backend/requirements.txt` (or split into optional extras that are gated at runtime).

## Duplication / Unused Code Hotspots

- Compatibility shims duplicate directory trees:
  - `backend/app/application/services/**` appears to be the canonical implementation.
  - `backend/app/services/**` contains many "Compatibility re-export" modules.
  - Impact: developer confusion and duplicated search results.
  - Recommendation: keep shims temporarily, but add a deprecation window and a tracked checklist to remove them once imports are migrated.

- Proto duplication (intentional but noteworthy):
  - `backend/protos/physics.proto` and `physics/protos/physics.proto`
  - Recommendation: document the source of truth and generation flow (who owns the proto, how to sync).

## Compose vs Docs Drift

- Some IDE/setup docs referenced in prior workflows appear to have moved into `docs/archive/`:
  - Example: `docs/archive/root_DEV_ENVIRONMENT_SETUP.md`, `docs/archive/root_IDE_CONFIGURATION_GUIDE.md`
  - Recommendation: keep one canonical onboarding path in `README.md` and `docs/DEVELOPER.md`, and clearly label `docs/archive/` as historical.

- Docker determinism improvements should be reflected consistently:
  - Explicit `build.target: production` for runtime services
  - Dev strict mode guardrail (`ENGINE_STRICT_MODE` default false in dev compose; true in prod-local)
  - Recommendation: ensure `docs/DEPLOYMENT.md` and `README.md` reflect the exact compose commands and strict-mode expectations.

## Prioritized Backlog

### P0 (Must-Fix For Production)

- Secrets: ensure no keys are tracked; rotate anything exposed; enforce `.env` handling policy.
- Dependency contract: runtime imports must be in `backend/requirements.txt` (or gated behind optional flags with explicit failure modes).
- Artifact control: remove large binaries/dumps from the tracked repo; add CI checks for oversized additions.
- RAG portability: eliminate absolute-drive paths in shipped runtime modules; move scripts/data out of import paths.

### P1 (Next)

- Remove compatibility shims (`backend/app/services/**`) after migrating imports to `backend/app/application/services/**`.
- Add CI gate to run dockerized tests (`docker compose -f docker-compose.test.yml run --rm api-test`).
- Add explicit docs for new endpoints:
  - Calibration (`/api/v1/calibration/*`)
  - DXF export (`/api/v1/results/{job_id}/dxf/{drawing_key}`)

### P2 (Later)

- Tighten typing/linting and keep a single source of truth for config defaults.
- Build a reproducible, documented "RAG build" pipeline (chunking, indexing, artifact publishing) outside the runtime container.

## Verification Commands (Suggested)

- Docker dev:
  - `docker compose -f docker-compose.yml down --remove-orphans`
  - `docker compose -f docker-compose.yml build --no-cache api worker migrate frontend nginx physics`
  - `docker compose -f docker-compose.yml up -d --force-recreate`
  - Verify rates file exists in containers:
    - `docker exec axiom-api sh -lc "ls -la /app/data/pwd_rates.json"`
    - `docker exec axiom-worker sh -lc "ls -la /app/data/pwd_rates.json"`

- Docker tests:
  - `docker compose -f docker-compose.test.yml run --rm api-test`

