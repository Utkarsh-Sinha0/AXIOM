#!/usr/bin/env bash
set -euo pipefail

if [[ -f .env ]]; then
  echo ".env already exists. Remove it first if you want to regenerate."
  exit 0
fi

cp .env.template .env
echo "Created .env from .env.template"
