#!/bin/bash
# Axiom Urban - Production Deployment Script
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "${SCRIPT_DIR}")"
COMPOSE_FILE="${PROJECT_DIR}/docker-compose.prod.yml"
COMPOSE_PROFILE="${COMPOSE_PROFILE:-local-redis}"
USE_LOCAL_REDIS="${USE_LOCAL_REDIS:-1}"
COMPOSE=(docker compose --profile "${COMPOSE_PROFILE}" -f "${COMPOSE_FILE}")
ENV_FILE="${PROJECT_DIR}/.env"
BACKUP_DIR="${PROJECT_DIR}/backups"
HEALTH_URL="${HEALTH_URL:-https://localhost/api/v1/health}"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

log_info() { echo -e "${GREEN}[INFO]${NC} $(date '+%Y-%m-%d %H:%M:%S') - $1"; }
log_warn() { echo -e "${YELLOW}[WARN]${NC} $(date '+%Y-%m-%d %H:%M:%S') - $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $(date '+%Y-%m-%d %H:%M:%S') - $1"; }
log_step() { echo -e "${BLUE}[STEP]${NC} $1"; }

preflight_checks() {
  log_step "Running pre-flight checks..."

  if ! command -v docker >/dev/null 2>&1; then
    log_error "Docker is not installed"
    exit 1
  fi

  if ! docker compose version >/dev/null 2>&1; then
    log_error "Docker Compose is not available"
    exit 1
  fi

  if ! command -v jq >/dev/null 2>&1; then
    log_error "jq is required for deployment health checks"
    exit 1
  fi

  if [ ! -f "${ENV_FILE}" ]; then
    log_error ".env file not found at ${ENV_FILE}"
    log_info "Create it with: cp .env.example .env"
    exit 1
  fi

  source "${ENV_FILE}"

  if [ -z "${POSTGRES_PASSWORD:-}" ]; then
    log_error "POSTGRES_PASSWORD not set in .env"
    exit 1
  fi

  if [ -z "${GEMINI_API_KEY:-}" ]; then
    log_error "GEMINI_API_KEY not set in .env (required for ingestion, orchestration, and report polishing)"
    exit 1
  fi

  if [ "${USE_LOCAL_REDIS}" = "1" ]; then
    local redis_password
    redis_password="${REDIS_PASSWORD:-axiom_redis_secret}"
    export PROD_REDIS_URL="${REDIS_URL_LOCAL:-redis://:${redis_password}@redis:6379/0}"
    log_info "Using local Redis profile '${COMPOSE_PROFILE}' for deterministic startup"
  elif [ -n "${PROD_REDIS_URL:-}" ]; then
    export PROD_REDIS_URL
  elif [ -n "${REDIS_URL:-}" ]; then
    export PROD_REDIS_URL="${REDIS_URL}"
  else
    log_error "PROD_REDIS_URL (or REDIS_URL) not set in .env when USE_LOCAL_REDIS=0"
    exit 1
  fi

  if [ ! -f "${PROJECT_DIR}/nginx/certs/fullchain.pem" ]; then
    log_warn "SSL certificate not found. HTTPS will not work."
  fi

  available_space=$(df -BG "${PROJECT_DIR}" | tail -1 | awk '{print $4}' | tr -d 'G')
  if [ "${available_space}" -lt 10 ]; then
    log_warn "Low disk space: ${available_space}GB available. Recommended: 10GB+"
  fi

  log_info "Pre-flight checks passed"
}

backup_database() {
  log_step "Backing up database..."

  mkdir -p "${BACKUP_DIR}"

  timestamp=$(date '+%Y%m%d_%H%M%S')
  backup_file="${BACKUP_DIR}/axiom_db_${timestamp}.sql.gz"

  if "${COMPOSE[@]}" ps postgres | grep -q "running"; then
    "${COMPOSE[@]}" exec -T postgres pg_dump -U axiom axiom | gzip > "${backup_file}"
    log_info "Database backed up to ${backup_file}"

    ls -t "${BACKUP_DIR}"/axiom_db_*.sql.gz 2>/dev/null | tail -n +8 | xargs -r rm
  else
    log_warn "Postgres not running, skipping backup"
  fi
}

build_images() {
  log_step "Building Docker images..."

  for service in api physics nginx; do
    if docker image inspect "axiom-${service}:latest" >/dev/null 2>&1; then
      docker tag "axiom-${service}:latest" "axiom-${service}:previous" >/dev/null 2>&1 || true
    fi
  done

  "${COMPOSE[@]}" build --parallel
  log_info "Images built successfully"
}

run_migrations() {
  log_step "Running database migrations..."

  "${COMPOSE[@]}" up -d postgres

  log_info "Waiting for PostgreSQL to be ready..."
  for i in {1..30}; do
    if "${COMPOSE[@]}" exec -T postgres pg_isready -U axiom >/dev/null 2>&1; then
      log_info "PostgreSQL is ready"
      break
    fi
    if [ "$i" -eq 30 ]; then
      log_error "PostgreSQL failed to start"
      exit 1
    fi
    sleep 2
  done

  # Use the one-shot migrate service defined in compose.
  "${COMPOSE[@]}" up --no-deps --force-recreate --abort-on-container-exit migrate

  if "${COMPOSE[@]}" ps migrate | grep -q "Exit 0"; then
    log_info "Migrations completed"
  else
    log_error "Migrate service did not exit successfully"
    "${COMPOSE[@]}" logs --tail=80 migrate
    exit 1
  fi
}

service_state() {
  local ps_json="$1"
  local service_name="$2"
  echo "${ps_json}" | jq -r --arg s "${service_name}" '[ .[] | select((.Service // "") == $s) ][0].State // ""'
}

service_health() {
  local ps_json="$1"
  local service_name="$2"
  echo "${ps_json}" | jq -r --arg s "${service_name}" '[ .[] | select((.Service // "") == $s) ][0].Health // ""'
}

service_exit_code() {
  local ps_json="$1"
  local service_name="$2"
  echo "${ps_json}" | jq -r --arg s "${service_name}" '[ .[] | select((.Service // "") == $s) ][0].ExitCode // ""'
}

deploy_services() {
  log_step "Deploying services..."

  "${COMPOSE[@]}" pull
  "${COMPOSE[@]}" up -d

  log_info "Services started. Waiting for steady state..."

  local critical_services=(postgres physics api worker frontend nginx)

  for i in {1..90}; do
    ps_json="$("${COMPOSE[@]}" ps --format json 2>/dev/null || echo "[]")"

    if [ "$(echo "${ps_json}" | jq 'length')" -eq 0 ]; then
      sleep 5
      continue
    fi

    unhealthy_count="$(echo "${ps_json}" | jq '[ .[] | select((.Health // "") == "unhealthy") ] | length')"
    if [ "${unhealthy_count}" -gt 0 ]; then
      sleep 5
      continue
    fi

    all_ready=true
    for svc in "${critical_services[@]}"; do
      state="$(service_state "${ps_json}" "${svc}")"
      health="$(service_health "${ps_json}" "${svc}")"

      if [ -z "${state}" ] || [ "${state}" != "running" ]; then
        all_ready=false
        break
      fi

      if [ -n "${health}" ] && [ "${health}" != "healthy" ] && [ "${health}" != "starting" ]; then
        all_ready=false
        break
      fi
    done

    migrate_state="$(service_state "${ps_json}" "migrate")"
    migrate_exit_code="$(service_exit_code "${ps_json}" "migrate")"
    if [ -n "${migrate_state}" ]; then
      if [ "${migrate_state}" = "running" ]; then
        all_ready=false
      elif [ "${migrate_state}" = "exited" ] && [ "${migrate_exit_code}" != "0" ]; then
        log_error "Migrate service exited with non-zero status (${migrate_exit_code})"
        "${COMPOSE[@]}" logs --tail=80 migrate
        exit 1
      fi
    fi

    if [ "${all_ready}" = true ]; then
      log_info "All steady-state services are healthy"
      return 0
    fi

    sleep 5
  done

  log_error "Some services failed to reach steady state"
  "${COMPOSE[@]}" ps
  "${COMPOSE[@]}" logs --tail=120
  exit 1
}

rollback() {
  log_step "Rolling back to previous version..."

  for service in api physics nginx; do
    if docker image inspect "axiom-${service}:previous" >/dev/null 2>&1; then
      docker tag "axiom-${service}:previous" "axiom-${service}:latest"
      log_info "Rolled back ${service}"
    else
      log_warn "No previous version found for ${service}"
    fi
  done

  "${COMPOSE[@]}" up -d
  log_info "Rollback completed"
}

health_check() {
  log_step "Running health checks..."

  for i in {1..20}; do
    if curl -kfsS "${HEALTH_URL}" >/dev/null 2>&1; then
      health_json="$(curl -ksS "${HEALTH_URL}")"
      overall="$(echo "${health_json}" | jq -r '.status // "unknown"')"
      db_status="$(echo "${health_json}" | jq -r '.checks.database.status // .database // "unknown"')"
      redis_status="$(echo "${health_json}" | jq -r '.checks.redis.status // .redis // "unknown"')"
      physics_status="$(echo "${health_json}" | jq -r '.checks.physics_engine.status // .physics_engine // "unknown"')"
      version="$(echo "${health_json}" | jq -r '.version // "unknown"')"

      log_info "Health check response:"
      echo "  Status: ${overall}"
      echo "  Database: ${db_status}"
      echo "  Redis: ${redis_status}"
      echo "  Physics: ${physics_status}"
      echo "  Version: ${version}"

      if [ "${overall}" != "healthy" ]; then
        log_error "Health endpoint reports non-healthy status"
        exit 1
      fi
      return 0
    fi
    sleep 3
  done

  log_error "Health check failed"
  exit 1
}

show_status() {
  log_step "Current deployment status:"
  echo
  "${COMPOSE[@]}" ps
  echo

  log_info "Container resource usage:"
  docker stats --no-stream --format "table {{.Container}}\t{{.CPUPerc}}\t{{.MemUsage}}"
}

main() {
  cd "${PROJECT_DIR}"

  case "${1:-deploy}" in
    --build|-b)
      preflight_checks
      backup_database
      build_images
      deploy_services
      health_check
      show_status
      ;;
    --migrate|-m)
      preflight_checks
      run_migrations
      ;;
    --rollback|-r)
      rollback
      health_check
      show_status
      ;;
    --status|-s)
      show_status
      ;;
    --backup)
      backup_database
      ;;
    deploy|*)
      preflight_checks
      backup_database
      deploy_services
      health_check
      show_status
      ;;
  esac

  log_info ""
  log_info "============================================"
  log_info "Deployment completed successfully"
  log_info "============================================"
  log_info ""
  log_info "Access the application at:"
  log_info "  - https://localhost"
  log_info "  - https://your-domain.com"
  log_info ""
  log_info "Useful commands:"
  log_info "  - View logs: docker compose -f docker-compose.prod.yml --profile local-redis logs -f"
  log_info "  - Monitor: ./scripts/monitor.sh"
  log_info "  - Backup: ./scripts/deploy.sh --backup"
  log_info ""
}

main "$@"
