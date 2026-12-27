#!/usr/bin/env bash
# Separate image-storage backup script for SwapNest (local dev or Supabase private Storage).
# NOTE: Supabase PostgreSQL backups do NOT include Storage bucket binaries.
# Usage:
#   STORAGE_BACKEND=supabase SUPABASE_URL=... SUPABASE_SERVICE_ROLE_KEY=... \
#     ./scripts/backup_media.sh ./backups ./backups/swapnest_media_manifest_*.csv
set -euo pipefail

OUT_DIR="${1:-./backups}"
MANIFEST_CSV="${2:-}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_BIN="${PYTHON_BIN:-python3}"

if [[ -n "$MANIFEST_CSV" ]]; then
  "$PYTHON_BIN" "$SCRIPT_DIR/media_backup_tool.py" backup --out "$OUT_DIR" --manifest "$MANIFEST_CSV"
else
  "$PYTHON_BIN" "$SCRIPT_DIR/media_backup_tool.py" backup --out "$OUT_DIR"
fi
