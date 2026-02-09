#!/bin/bash
# AXIOM Urban V2.0 - Database Initialization Script
# Waits for PostgreSQL and runs Alembic migrations

set -e

echo "[$(date)] Waiting for PostgreSQL..."

# Wait for PostgreSQL to be ready
until PGPASSWORD="$POSTGRES_PASSWORD" psql -h "${POSTGRES_HOST:-postgres}" -U "${POSTGRES_USER:-axiom}" -d "${POSTGRES_DB:-axiom}" -c '\q' 2>/dev/null; do
    echo "[$(date)] PostgreSQL is unavailable - sleeping..."
    sleep 2
done

echo "[$(date)] PostgreSQL is ready!"

# Run Alembic migrations
echo "[$(date)] Running database migrations..."
cd /app
alembic upgrade head

echo "[$(date)] Migrations completed successfully!"
