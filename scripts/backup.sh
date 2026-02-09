#!/bin/bash
# AXIOM Urban V3.0 - Database Backup Script
# Sprint 7: DevOps & Production Deployment - S7-T8
# Run daily via cron: 0 2 * * * /opt/axiom/scripts/backup.sh

set -e

# Configuration
BACKUP_DIR="${BACKUP_DIR:-/backup}"
POSTGRES_HOST="${POSTGRES_HOST:-postgres}"
POSTGRES_USER="${POSTGRES_USER:-axiom}"
POSTGRES_DB="${POSTGRES_DB:-axiom}"
RETENTION_DAYS="${RETENTION_DAYS:-7}"
S3_BUCKET="${S3_BUCKET:-axiom-backups}"
BACKUP_TYPE="${BACKUP_TYPE:-local}"  # local, s3, both
LOG_FILE="${LOG_FILE:-/var/log/axiom-backup.log}"

# Create backup directory if not exists
mkdir -p "$BACKUP_DIR"
mkdir -p "$(dirname "$LOG_FILE")"

# Logging function
log() {
    echo "[$(date)] $1" | tee -a "$LOG_FILE"
}

# Generate backup filename with timestamp
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
BACKUP_FILE="$BACKUP_DIR/axiom_${TIMESTAMP}.sql.gz"
BACKUP_FILE_JSON="$BACKUP_DIR/axiom_${TIMESTAMP}.json"

log "Starting backup process..."
log "Backup type: $BACKUP_TYPE"
log "Retention period: $RETENTION_DAYS days"

# Check database connection before backup
log "Checking database connection..."
if ! PGPASSWORD="$POSTGRES_PASSWORD" pg_isready -h "$POSTGRES_HOST" -U "$POSTGRES_USER" -d "$POSTGRES_DB"; then
    log "ERROR: Database is not ready"
    exit 1
fi

# Get database size before backup
DB_SIZE=$(PGPASSWORD="$POSTGRES_PASSWORD" psql -h "$POSTGRES_HOST" -U "$POSTGRES_USER" -d "$POSTGRES_DB" -t -c "SELECT pg_size_pretty(pg_database_size('$POSTGRES_DB'))")
log "Database size: $DB_SIZE"

# Perform SQL backup
log "Starting SQL backup..."
PGPASSWORD="$POSTGRES_PASSWORD" pg_dump \
    -h "$POSTGRES_HOST" \
    -U "$POSTGRES_USER" \
    -d "$POSTGRES_DB" \
    --format=plain \
    --no-owner \
    --no-privileges \
    --verbose \
    | gzip > "$BACKUP_FILE"

# Verify backup was created
if [ ! -f "$BACKUP_FILE" ]; then
    log "ERROR: Backup file was not created"
    exit 1
fi

# Get backup size
BACKUP_SIZE=$(du -h "$BACKUP_FILE" | cut -f1)
log "SQL backup completed: $BACKUP_FILE ($BACKUP_SIZE)"

# Create backup metadata
log "Creating backup metadata..."
cat > "$BACKUP_FILE_JSON" << EOF
{
    "timestamp": "$(date -Iseconds)",
    "database": "$POSTGRES_DB",
    "host": "$POSTGRES_HOST",
    "backup_file": "$(basename "$BACKUP_FILE")",
    "backup_size": "$BACKUP_SIZE",
    "database_size": "$DB_SIZE",
    "backup_type": "sql",
    "compression": "gzip"
}
EOF

# Test backup integrity
log "Testing backup integrity..."
if gzip -t "$BACKUP_FILE"; then
    log "Backup integrity check passed"
else
    log "ERROR: Backup integrity check failed"
    rm "$BACKUP_FILE"
    rm "$BACKUP_FILE_JSON"
    exit 1
fi

# Upload to S3 if configured
if [[ "$BACKUP_TYPE" == "s3" || "$BACKUP_TYPE" == "both" ]]; then
    if command -v aws &> /dev/null; then
        log "Uploading backup to S3 bucket: $S3_BUCKET"
        
        # Upload SQL backup
        aws s3 cp "$BACKUP_FILE" "s3://$S3_BUCKET/database/" --storage-class STANDARD_IA
        
        # Upload metadata
        aws s3 cp "$BACKUP_FILE_JSON" "s3://$S3_BUCKET/database/metadata/" --storage-class STANDARD_IA
        
        log "S3 upload completed"
    else
        log "WARNING: AWS CLI not found, skipping S3 upload"
    fi
fi

# Clean up old backups
log "Cleaning up backups older than $RETENTION_DAYS days..."
DELETED_COUNT=$(find "$BACKUP_DIR" -name "axiom_*.sql.gz" -mtime +$RETENTION_DAYS -delete -print | wc -l)
DELETED_JSON_COUNT=$(find "$BACKUP_DIR" -name "axiom_*.json" -mtime +$RETENTION_DAYS -delete -print | wc -l)
log "Deleted $DELETED_COUNT SQL backups and $DELETED_JSON_COUNT metadata files"

# Clean up old S3 backups if configured
if [[ "$BACKUP_TYPE" == "s3" || "$BACKUP_TYPE" == "both" ]]; then
    if command -v aws &> /dev/null; then
        log "Cleaning up old S3 backups..."
        aws s3 ls "s3://$S3_BUCKET/database/" | while read -r line; do
            createDate=$(echo "$line" | awk '{print $1" "$2}')
            fileName=$(echo "$line" | awk '{print $4}')
            
            # Convert date to epoch time for comparison
            fileEpoch=$(date -d "$createDate" +%s)
            cutoffEpoch=$(date -d "$RETENTION_DAYS days ago" +%s)
            
            if [ "$fileEpoch" -lt "$cutoffEpoch" ]; then
                aws s3 rm "s3://$S3_BUCKET/database/$fileName"
                log "Deleted old S3 backup: $fileName"
            fi
        done
    fi
fi

# List remaining backups
log "Current local backups:"
ls -lh "$BACKUP_DIR"/axiom_*.sql.gz 2>/dev/null | while read -r line; do
    log "  $line"
done

# Generate backup report
TOTAL_SIZE=$(du -sh "$BACKUP_DIR" 2>/dev/null | cut -f1 || echo "0")
BACKUP_COUNT=$(find "$BACKUP_DIR" -name "axiom_*.sql.gz" | wc -l)

log "Backup process completed successfully"
log "Summary:"
log "  Total backups: $BACKUP_COUNT"
log "  Total backup size: $TOTAL_SIZE"
log "  Latest backup: $(basename "$BACKUP_FILE")"
log "  Log file: $LOG_FILE"

# Send notification if configured (placeholder)
if [ -n "$NOTIFICATION_WEBHOOK" ]; then
    log "Sending backup notification..."
    curl -X POST "$NOTIFICATION_WEBHOOK" \
        -H "Content-Type: application/json" \
        -d "{\"text\":\"✅ AXIOM Urban backup completed\\nDatabase: $POSTGRES_DB\\nSize: $BACKUP_SIZE\\nFile: $(basename "$BACKUP_FILE")\"}" \
        2>/dev/null || log "Failed to send notification"
fi

exit 0
