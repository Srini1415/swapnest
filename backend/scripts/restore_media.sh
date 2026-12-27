#!/usr/bin/env bash
# Separate image-storage restore script with SHA-256 checksum verification.
# Usage:
#   STORAGE_BACKEND=supabase SUPABASE_URL=... SUPABASE_SERVICE_ROLE_KEY=... \
#     ./scripts/restore_media.sh ./backups/swapnest_media_YYYYMMDD_HHMMSS.tar.gz
set -euo pipefail

ARCHIVE_FILE="${1:-}"
if [[ -z "$ARCHIVE_FILE" || ! -f "$ARCHIVE_FILE" ]]; then
  echo "Usage: $0 <media_backup.tar.gz>" >&2
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_BIN="${PYTHON_BIN:-python3}"

"$PYTHON_BIN" "$SCRIPT_DIR/media_backup_tool.py" restore --archive "$ARCHIVE_FILE"
