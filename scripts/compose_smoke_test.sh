#!/usr/bin/env bash
set -euo pipefail

COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.yml}"
BASE_URL="${BASE_URL:-http://localhost:3080}"
API_BASE="${API_BASE:-${BASE_URL}/api/v1}"
MAX_WAIT_SECONDS="${MAX_WAIT_SECONDS:-300}"
JOB_TIMEOUT_SECONDS="${JOB_TIMEOUT_SECONDS:-900}"
POLL_INTERVAL_SECONDS="${POLL_INTERVAL_SECONDS:-5}"
COMPOSE_PROFILES="${COMPOSE_PROFILES:-}"
COMPOSE=(docker compose -f "${COMPOSE_FILE}")

if [[ -n "${COMPOSE_PROFILES}" ]]; then
  # Allow comma or space separated profiles: "local-redis" or "local-redis,foo"
  profiles="${COMPOSE_PROFILES//,/ }"
  for p in ${profiles}; do
    COMPOSE+=(--profile "${p}")
  done
fi

CURL_INSECURE="${CURL_INSECURE:-0}"
CURL_EXTRA_ARGS="${CURL_EXTRA_ARGS:-}"

curl_common_args=(-sS)
if [[ "${CURL_INSECURE}" == "1" || "${CURL_INSECURE,,}" == "true" ]]; then
  curl_common_args+=(-k)
fi
if [[ -n "${CURL_EXTRA_ARGS}" ]]; then
  # shellcheck disable=SC2206
  curl_common_args+=(${CURL_EXTRA_ARGS})
fi

curl_do() {
  curl "${curl_common_args[@]}" "$@"
}

json_get() {
  local key="$1"
  if command -v jq >/dev/null 2>&1; then
    jq -r --arg key "$key" 'getpath(($key | split("."))) // ""'
    return
  fi

  if command -v python3 >/dev/null 2>&1; then
    python3 -c 'import json,sys; data=json.load(sys.stdin); key=sys.argv[1];
parts=key.split(".");
cur=data
for p in parts:
    if isinstance(cur, dict):
        cur=cur.get(p)
    else:
        cur=None
        break
print("" if cur is None else cur)' "$key"
    return
  fi

  if command -v python >/dev/null 2>&1; then
    python -c 'import json,sys; data=json.load(sys.stdin); key=sys.argv[1];
parts=key.split(".");
cur=data
for p in parts:
    if isinstance(cur, dict):
        cur=cur.get(p)
    else:
        cur=None
        break
print("" if cur is None else cur)' "$key"
    return
  fi

  if command -v py >/dev/null 2>&1; then
    py -3 -c 'import json,sys; data=json.load(sys.stdin); key=sys.argv[1];
parts=key.split(".");
cur=data
for p in parts:
    if isinstance(cur, dict):
        cur=cur.get(p)
    else:
        cur=None
        break
print("" if cur is None else cur)' "$key"
    return
  fi

  echo "No JSON parser available (jq/python3/python/py)" >&2
  exit 1
}

echo "Starting services with ${COMPOSE_FILE}"
"${COMPOSE[@]}" up -d --build

echo "Waiting for health endpoints ..."
start_time="$(date +%s)"
while true; do
  if curl_do -f "${API_BASE}/health/live" >/dev/null 2>&1; then
    if curl_do -f "${API_BASE}/health" >/dev/null 2>&1; then
      break
    fi
  fi

  now="$(date +%s)"
  if (( now - start_time > MAX_WAIT_SECONDS )); then
    echo "Health endpoints did not become ready within ${MAX_WAIT_SECONDS}s" >&2
    "${COMPOSE[@]}" ps
    exit 1
  fi
  sleep "${POLL_INTERVAL_SECONDS}"
done

echo "Creating analysis smoke job ..."
create_response="$(curl_do -f -X POST "${API_BASE}/analysis" \
  -H "Content-Type: application/json" \
  -d '{"lat":12.9716,"lon":77.5946,"radius_m":800}')"

job_id="$(printf '%s' "${create_response}" | json_get job_id)"
if [ -z "${job_id}" ]; then
  echo "Failed to extract job_id from analysis create response" >&2
  echo "Response: ${create_response}" >&2
  exit 1
fi

echo "Created job ${job_id}. Polling status ..."
job_start="$(date +%s)"
while true; do
  status_response="$(curl_do -f "${API_BASE}/analysis/${job_id}")"
  job_status="$(printf '%s' "${status_response}" | json_get status)"

  if [ "${job_status}" = "completed" ]; then
    break
  fi

  if [ "${job_status}" = "failed" ]; then
    error_message="$(printf '%s' "${status_response}" | json_get error_message)"
    echo "Job ${job_id} failed: ${error_message}" >&2
    exit 1
  fi

  now="$(date +%s)"
  if (( now - job_start > JOB_TIMEOUT_SECONDS )); then
    echo "Job ${job_id} did not complete within ${JOB_TIMEOUT_SECONDS}s" >&2
    echo "Last status: ${status_response}" >&2
    exit 1
  fi

  sleep "${POLL_INTERVAL_SECONDS}"
done

echo "Validating results and PDF endpoints ..."
results_response="$(curl_do -f "${API_BASE}/results/${job_id}")"
pdf_info_response="$(curl_do -f "${API_BASE}/results/${job_id}/pdf")"

summary="$(printf '%s' "${results_response}" | json_get summary)"
pdf_url="$(printf '%s' "${results_response}" | json_get pdf_url)"

if [ -z "${summary}" ]; then
  echo "Results payload did not include summary" >&2
  exit 1
fi

if [ -z "${pdf_url}" ]; then
  pdf_url="$(printf '%s' "${pdf_info_response}" | json_get pdf_url)"
fi

if [ -z "${pdf_url}" ]; then
  echo "PDF URL not returned by results endpoints" >&2
  exit 1
fi

if [[ "${pdf_url}" =~ ^https?:// ]]; then
  download_url="${pdf_url}"
else
  download_url="${BASE_URL}${pdf_url}"
fi

pdf_file="${TMPDIR:-/tmp}/axiom-smoke-${job_id}.pdf"
curl_do -fL "${download_url}" -o "${pdf_file}"

if [ ! -s "${pdf_file}" ]; then
  echo "Downloaded PDF is empty: ${pdf_file}" >&2
  exit 1
fi

echo "Smoke test completed successfully for job ${job_id}"
echo "PDF saved at ${pdf_file}"
