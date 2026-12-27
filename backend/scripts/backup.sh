#!/usr/bin/env bash
# SwapNest PostgreSQL + Storage Manifest Backup Script
# Usage: DATABASE_URL="postgresql://..." BACKUP_DIR="./backups" ./backend/scripts/backup.sh
set -euo pipefail

: "${DATABASE_URL:?DATABASE_URL must be set to your PostgreSQL connection string}"
BACKUP_DIR="${BACKUP_DIR:-./backups}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$BACKUP_DIR"

DB_FILE="$BACKUP_DIR/swapnest_db_${STAMP}.dump"
MANIFEST_FILE="$BACKUP_DIR/swapnest_media_manifest_${STAMP}.csv"

echo "Backing up PostgreSQL public schema to $DB_FILE..."
pg_dump "$DATABASE_URL" --schema=public --format=custom --no-owner --no-privileges --file="$DB_FILE"

echo "Exporting media_objects manifest to $MANIFEST_FILE..."
psql "$DATABASE_URL" -c "\copy (SELECT id, owner_id, scope, object_path, mime_type, size_bytes, created_at FROM media_objects ORDER BY created_at) TO STDOUT WITH CSV HEADER" > "$MANIFEST_FILE"

echo "Backup complete:"
ls -lh "$DB_FILE" "$MANIFEST_FILE"
