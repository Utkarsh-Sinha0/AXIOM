#!/bin/bash
# Axiom Urban - Monitoring Script
# Usage:
#   ./monitor.sh              # One-time status check
#   ./monitor.sh --watch      # Continuous monitoring
#   ./monitor.sh --json       # JSON output
#   ./monitor.sh --alert      # Alert check only
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "${SCRIPT_DIR}")"
COMPOSE_FILE="${PROJECT_DIR}/docker-compose.prod.yml"
COMPOSE_PROFILE="${COMPOSE_PROFILE:-local-redis}"

if [ ! -f "${COMPOSE_FILE}" ]; then
  COMPOSE_FILE="${PROJECT_DIR}/docker-compose.yml"
fi
COMPOSE=(docker compose --profile "${COMPOSE_PROFILE}" -f "${COMPOSE_FILE}")

DISK_WARN_PERCENT=80
DISK_CRIT_PERCENT=90
MEM_WARN_PERCENT=80
MEM_CRIT_PERCENT=90
CPU_WARN_PERCENT=80
POSTGRES_CONN_WARN=80

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
WHITE='\033[1;37m'
NC='\033[0m'

status_icon() {
  case "$1" in
    ok|healthy|connected|available|running|alive) echo "[OK]" ;;
    warn|warning|starting) echo "[WARN]" ;;
    error|critical|unhealthy|disconnected|unavailable|dead|exited|failed|unreachable) echo "[ERR]" ;;
    *) echo "[....]" ;;
  esac
}

print_header() {
  echo -e "${CYAN}====================================================================${NC}"
  echo -e "${CYAN} Axiom Urban Monitor - $(date '+%Y-%m-%d %H:%M:%S')${NC}"
  echo -e "${CYAN} Compose file: ${COMPOSE_FILE}${NC}"
  echo -e "${CYAN}====================================================================${NC}"
  echo
}

check_health_endpoint() {
  local response
  for url in "https://localhost/api/v1/health" "http://localhost:3080/api/v1/health" "http://localhost:8000/api/v1/health"; do
    if response=$(curl -kfsS --max-time 5 "$url" 2>/dev/null); then
      echo "$response"
      return 0
    fi
  done

  echo '{"status":"unreachable","checks":{}}'
  return 1
}

health_check_value() {
  local json="$1"
  local path_expr="$2"
  if command -v jq >/dev/null 2>&1; then
    echo "$json" | jq -r "$path_expr // \"unknown\"" 2>/dev/null
  else
    echo "unknown"
  fi
}

display_health_status() {
  echo -e "${BLUE}--- API Health ------------------------------------------------------${NC}"
  local health_json
  health_json="$(check_health_endpoint)"

  local overall
  local db_status
  local redis_status
  local physics_status
  local version
  overall="$(health_check_value "$health_json" '.status')"
  db_status="$(health_check_value "$health_json" '.checks.database.status')"
  redis_status="$(health_check_value "$health_json" '.checks.redis.status')"
  physics_status="$(health_check_value "$health_json" '.checks.physics_engine.status')"
  version="$(health_check_value "$health_json" '.version')"

  echo "  $(status_icon "$overall") Overall:  $overall"
  echo "  $(status_icon "$db_status") Postgres: $db_status"
  echo "  $(status_icon "$redis_status") Redis:    $redis_status"
  echo "  $(status_icon "$physics_status") Physics:  $physics_status"
  echo "  [INFO] Version: $version"
  echo
}

display_container_status() {
  echo -e "${BLUE}--- Container Status ------------------------------------------------${NC}"
  local ps_json
  ps_json="$("${COMPOSE[@]}" ps --format json 2>/dev/null || echo "[]")"

  if [ "$ps_json" = "[]" ]; then
    echo "  [ERR] No containers found"
    echo
    return
  fi

  if command -v jq >/dev/null 2>&1; then
    echo "$ps_json" | jq -r '.[] | "  " + (.Service // .Name // "unknown") + " state=" + (.State // "unknown") + " health=" + (.Health // "n/a") + " exit=" + ((.ExitCode // "")|tostring)'
  else
    "${COMPOSE[@]}" ps
  fi
  echo
}

display_resource_usage() {
  echo -e "${BLUE}--- Resource Usage --------------------------------------------------${NC}"
  docker stats --no-stream --format '  {{.Name}} CPU={{.CPUPerc}} MEM={{.MemUsage}}' 2>/dev/null || echo "  Unable to read docker stats"
  echo
}

display_disk_usage() {
  echo -e "${BLUE}--- Disk Usage ------------------------------------------------------${NC}"
  local disk_line
  local used
  disk_line="$(df -h / | tail -1)"
  used="$(echo "$disk_line" | awk '{print $5}' | tr -d '%')"

  if [ "$used" -ge "$DISK_CRIT_PERCENT" ]; then
    echo "  [ERR] Root filesystem usage: ${used}%"
  elif [ "$used" -ge "$DISK_WARN_PERCENT" ]; then
    echo "  [WARN] Root filesystem usage: ${used}%"
  else
    echo "  [OK] Root filesystem usage: ${used}%"
  fi

  docker system df --format '  {{.Type}} Size={{.Size}} Reclaimable={{.Reclaimable}}' 2>/dev/null || true
  echo
}

display_database_stats() {
  echo -e "${BLUE}--- PostgreSQL Statistics -------------------------------------------${NC}"
  local db_stats
  db_stats="$("${COMPOSE[@]}" exec -T postgres psql -U axiom -d axiom -t -c "
    SELECT json_build_object(
      'connections', (SELECT count(*) FROM pg_stat_activity),
      'max_connections', (SELECT setting::int FROM pg_settings WHERE name = 'max_connections'),
      'database_size', pg_size_pretty(pg_database_size('axiom'))
    );
  " 2>/dev/null || true)"

  if [ -n "$db_stats" ] && command -v jq >/dev/null 2>&1; then
    connections="$(echo "$db_stats" | jq -r '.connections // 0' 2>/dev/null || echo 0)"
    max_connections="$(echo "$db_stats" | jq -r '.max_connections // 100' 2>/dev/null || echo 100)"
    db_size="$(echo "$db_stats" | jq -r '.database_size // "unknown"' 2>/dev/null || echo unknown)"
    conn_pct=$(( connections * 100 / (max_connections == 0 ? 1 : max_connections) ))
    if [ "$conn_pct" -ge "$POSTGRES_CONN_WARN" ]; then
      echo "  [WARN] Connections: ${connections}/${max_connections} (${conn_pct}%)"
    else
      echo "  [OK] Connections: ${connections}/${max_connections} (${conn_pct}%)"
    fi
    echo "  [INFO] Database size: ${db_size}"
  else
    echo "  [WARN] PostgreSQL stats unavailable"
  fi
  echo
}

display_redis_stats() {
  echo -e "${BLUE}--- Redis Statistics ------------------------------------------------${NC}"
  local redis_info
  redis_info="$("${COMPOSE[@]}" exec -T redis redis-cli INFO 2>/dev/null || true)"

  if [ -n "$redis_info" ]; then
    used_memory="$(echo "$redis_info" | grep '^used_memory_human:' | cut -d: -f2 | tr -d '\r')"
    clients="$(echo "$redis_info" | grep '^connected_clients:' | cut -d: -f2 | tr -d '\r')"
    echo "  [OK] Memory used: ${used_memory:-unknown}"
    echo "  [OK] Connected clients: ${clients:-unknown}"
  else
    echo "  [WARN] Redis stats unavailable (expected when using external Redis)"
  fi
  echo
}

display_recent_errors() {
  echo -e "${BLUE}--- Recent Errors (10m) ---------------------------------------------${NC}"
  local errors
  errors="$("${COMPOSE[@]}" logs --since 10m 2>&1 | grep -iE '(error|exception|failed|critical)' | tail -5 || true)"
  if [ -n "$errors" ]; then
    while IFS= read -r line; do
      echo "  [ERR] ${line}"
    done <<< "$errors"
  else
    echo "  [OK] No recent errors detected"
  fi
  echo
}

check_alerts() {
  local alerts=()

  disk_used="$(df / | tail -1 | awk '{print $5}' | tr -d '%')"
  if [ "$disk_used" -ge "$DISK_CRIT_PERCENT" ]; then
    alerts+=("CRITICAL: Disk usage at ${disk_used}%")
  elif [ "$disk_used" -ge "$DISK_WARN_PERCENT" ]; then
    alerts+=("WARNING: Disk usage at ${disk_used}%")
  fi

  health_json="$(check_health_endpoint)"
  overall_status="$(health_check_value "$health_json" '.status')"
  if [ "$overall_status" != "healthy" ]; then
    alerts+=("CRITICAL: API health status is ${overall_status}")
  fi

  ps_json="$("${COMPOSE[@]}" ps --format json 2>/dev/null || echo "[]")"
  if [ "$ps_json" != "[]" ] && command -v jq >/dev/null 2>&1; then
    # Steady-state services expected to remain running.
    critical=(postgres physics api worker frontend nginx)
    if [ "$(basename "$COMPOSE_FILE")" = "docker-compose.yml" ]; then
      critical+=(redis)
    fi

    for svc in "${critical[@]}"; do
      state="$(echo "$ps_json" | jq -r --arg s "$svc" '[ .[] | select((.Service // "") == $s) ][0].State // ""')"
      if [ -z "$state" ] || [ "$state" != "running" ]; then
        alerts+=("CRITICAL: Service ${svc} is not running")
      fi
    done

    migrate_state="$(echo "$ps_json" | jq -r '[ .[] | select((.Service // "") == "migrate") ][0].State // ""')"
    migrate_exit="$(echo "$ps_json" | jq -r '[ .[] | select((.Service // "") == "migrate") ][0].ExitCode // ""')"
    if [ -n "$migrate_state" ] && [ "$migrate_state" = "exited" ] && [ "$migrate_exit" != "0" ]; then
      alerts+=("CRITICAL: migrate exited with status ${migrate_exit}")
    fi
  fi

  if [ ${#alerts[@]} -eq 0 ]; then
    echo -e "${GREEN}[OK]${NC} All systems operational"
    return 0
  fi

  for alert in "${alerts[@]}"; do
    if [[ "$alert" == CRITICAL* ]]; then
      echo -e "${RED}[ALERT]${NC} $alert"
    else
      echo -e "${YELLOW}[WARN]${NC} $alert"
    fi
  done
  return 1
}

output_json() {
  local health
  local disk_used
  local container_count
  local running_count
  local ps_json

  health="$(check_health_endpoint)"
  disk_used="$(df / | tail -1 | awk '{print $5}' | tr -d '%')"
  ps_json="$("${COMPOSE[@]}" ps --format json 2>/dev/null || echo "[]")"

  if command -v jq >/dev/null 2>&1; then
    container_count="$(echo "$ps_json" | jq 'length')"
    running_count="$(echo "$ps_json" | jq '[ .[] | select((.State // "") == "running") ] | length')"

    jq -n \
      --argjson health "$health" \
      --arg timestamp "$(date -Iseconds)" \
      --arg disk_percent "$disk_used" \
      --arg containers_total "$container_count" \
      --arg containers_running "$running_count" \
      '{
        timestamp: $timestamp,
        health: $health,
        system: {
          disk_used_percent: ($disk_percent | tonumber),
          containers_total: ($containers_total | tonumber),
          containers_running: ($containers_running | tonumber)
        }
      }'
  else
    echo "{\"timestamp\":\"$(date -Iseconds)\",\"health\":$health}"
  fi
}

main() {
  case "${1:-status}" in
    --watch|-w)
      while true; do
        clear
        print_header
        display_health_status
        display_container_status
        display_resource_usage
        display_disk_usage
        echo -e "${WHITE}Refreshing every 10 seconds... Press Ctrl+C to exit${NC}"
        sleep 10
      done
      ;;
    --json|-j)
      output_json
      ;;
    --alert|-a)
      check_alerts
      ;;
    --full|-f)
      print_header
      display_health_status
      display_container_status
      display_resource_usage
      display_disk_usage
      display_database_stats
      display_redis_stats
      display_recent_errors
      ;;
    status|*)
      print_header
      display_health_status
      display_container_status
      display_resource_usage
      display_disk_usage
      ;;
  esac
}

main "$@"
