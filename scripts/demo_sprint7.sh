#!/usr/bin/env bash
set -euo pipefail

echo "Sprint 7 demo: report generation pipeline"
echo "1) Ensure backend dependencies are installed."
echo "2) Run the backend service, then trigger an analysis job."
echo "3) Fetch results via /api/v1/results/{job_id} and download PDF."
echo ""
echo "Example (adjust base URL/IDs as needed):"
echo "  curl -X GET http://localhost:8000/api/v1/results/<job_id> | jq"
echo "  open http://localhost:8000/static/reports/<job_id>.pdf"
