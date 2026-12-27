#!/usr/bin/env bash
# SwapNest PostgreSQL Restore & Verification Script
# Usage: DATABASE_URL="postgresql://..." ./backend/scripts/restore.sh ./backups/swapnest_db_<STAMP>.dump
set -euo pipefail

: "${DATABASE_URL:?DATABASE_URL must be set to the target PostgreSQL connection string}"
DUMP_FILE="${1:?Usage: restore.sh <path-to-swapnest_db.dump>}"

if [ ! -f "$DUMP_FILE" ]; then
  echo "Backup file not found: $DUMP_FILE" >&2
  exit 1
fi

echo "Restoring public schema from $DUMP_FILE into target PostgreSQL database..."
pg_restore --schema=public --single-transaction --exit-on-error --clean --if-exists --no-owner --no-privileges --dbname="$DATABASE_URL" "$DUMP_FILE"

echo "Verifying restored row counts and credit balance sum..."
psql "$DATABASE_URL" -c "
SELECT 'user' AS table_name, COUNT(*) AS rows FROM \"user\"
UNION ALL SELECT 'home', COUNT(*) FROM home
UNION ALL SELECT 'swap', COUNT(*) FROM swap
UNION ALL SELECT 'community_listings', COUNT(*) FROM community_listings
UNION ALL SELECT 'community_offers', COUNT(*) FROM community_offers
UNION ALL SELECT 'media_objects', COUNT(*) FROM media_objects;
SELECT COALESCE(SUM(credits), 0) AS total_credits FROM \"user\";
"
echo "Restore verification complete."
