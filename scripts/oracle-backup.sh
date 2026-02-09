#!/usr/bin/env bash
# ============================================================================
# AXIOM Urban V4.0 - PostgreSQL Backup Script for Oracle Cloud
#
# Creates a compressed pg_dump and optionally uploads to Oracle Object Storage.
#
# Usage:
#   chmod +x scripts/oracle-backup.sh
#   ./scripts/oracle-backup.sh              # Local backup only
#   ./scripts/oracle-backup.sh --upload     # Backup + upload to object storage
#
# Cron example (daily at 2 AM):
#   0 2 * * * /opt/axiom/scripts/oracle-backup.sh --upload >> /var/log/axiom-backup.log 2>&1
# ============================================================================

set -euo pipefail

AXIOM_DIR="${AXIOM_DIR:-/opt/axiom}"
BACKUP_DIR="${BACKUP_DIR:-/opt/axiom/backups}"
RETENTION_DAYS="${RETENTION_DAYS:-7}"
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
UPLOAD="${1:-}"

# Object Storage config (set in .env or environment)
OCI_BUCKET="${OCI_BUCKET:-axiom-backups}"
OCI_NAMESPACE="${OCI_NAMESPACE:-}"
OCI_REGION="${OCI_REGION:-us-ashburn-1}"

# Load .env for database credentials
if [ -f "$AXIOM_DIR/.env" ]; then
  set -a
  # shellcheck disable=SC1091
  source "$AXIOM_DIR/.env"
  set +a
fi

POSTGRES_USER="${POSTGRES_USER:-axiom}"
POSTGRES_DB="${POSTGRES_DB:-axiom}"
CONTAINER_NAME="axiom-postgres-prod"

mkdir -p "$BACKUP_DIR"

BACKUP_FILE="$BACKUP_DIR/axiom_${TIMESTAMP}.sql.gz"

echo "[$(date)] Starting PostgreSQL backup..."

# Run pg_dump inside the Docker container and compress
docker exec "$CONTAINER_NAME" \
  pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=plain --no-owner --no-acl \
  | gzip > "$BACKUP_FILE"

BACKUP_SIZE=$(du -h "$BACKUP_FILE" | cut -f1)
echo "[$(date)] Backup created: $BACKUP_FILE ($BACKUP_SIZE)"

# Clean up old backups
echo "[$(date)] Cleaning backups older than $RETENTION_DAYS days..."
find "$BACKUP_DIR" -name "axiom_*.sql.gz" -mtime +$RETENTION_DAYS -delete
REMAINING=$(find "$BACKUP_DIR" -name "axiom_*.sql.gz" | wc -l)
echo "[$(date)] $REMAINING backups remaining."

# Optional: upload to Oracle Object Storage
if [ "$UPLOAD" = "--upload" ]; then
  if command -v oci &>/dev/null && [ -n "$OCI_NAMESPACE" ]; then
    echo "[$(date)] Uploading to Oracle Object Storage..."
    OCI_OBJECT_NAME="backups/axiom_${TIMESTAMP}.sql.gz"
    oci os object put \
      --namespace "$OCI_NAMESPACE" \
      --bucket-name "$OCI_BUCKET" \
      --name "$OCI_OBJECT_NAME" \
      --file "$BACKUP_FILE" \
      --region "$OCI_REGION" \
      --no-retry
    echo "[$(date)] Uploaded to oci://$OCI_BUCKET/$OCI_OBJECT_NAME"
  else
    echo "[$(date)] OCI CLI not configured; skipping upload."
    echo "  Install: https://docs.oracle.com/en-us/iaas/Content/API/SDKDocs/cliinstall.htm"
    echo "  Then set OCI_NAMESPACE in your .env"
  fi
fi

echo "[$(date)] Backup complete."
