#!/usr/bin/env bash
# Axiom Urban - Local Docker Startup Script
# Usage: ./scripts/start.sh
set -euo pipefail

cd "$(dirname "$0")/.."

COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.yml}"
MAX_WAIT_SECONDS="${MAX_WAIT_SECONDS:-240}"
POLL_INTERVAL_SECONDS="${POLL_INTERVAL_SECONDS:-5}"
COMPOSE=(docker compose -f "${COMPOSE_FILE}")

echo "=== Axiom Urban - Local Docker Startup ==="

if [ ! -f .env ]; then
  cp .env.example .env
  echo "[OK] Created .env from .env.example"
  echo "Edit .env and set required keys before running heavy analysis jobs."
else
  echo "[OK] .env already exists"
fi

echo
echo "Starting services from ${COMPOSE_FILE} ..."
"${COMPOSE[@]}" up -d --build

echo
echo "Waiting for ingress/API health ..."
start_time="$(date +%s)"
while true; do
  if curl -fsS "http://localhost:3080/api/v1/health/live" >/dev/null 2>&1; then
    if curl -fsS "http://localhost:3080/api/v1/health" >/dev/null 2>&1; then
      break
    fi
  fi

  now="$(date +%s)"
  if (( now - start_time >= MAX_WAIT_SECONDS )); then
    echo "[ERROR] Health checks did not pass within ${MAX_WAIT_SECONDS}s"
    echo
    "${COMPOSE[@]}" ps
    echo
    "${COMPOSE[@]}" logs --tail=80 api physics nginx
    exit 1
  fi
  sleep "${POLL_INTERVAL_SECONDS}"
done

echo "[OK] Ingress health checks passed"
echo
"${COMPOSE[@]}" ps
echo
echo "Application endpoints:"
echo "  Frontend:     http://localhost:3080/"
echo "  API Health:   http://localhost:3080/api/v1/health"
echo "  API Live:     http://localhost:3080/api/v1/health/live"
echo "  API Docs:     http://localhost:8000/api/docs"