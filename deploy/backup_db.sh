#!/usr/bin/env bash
# Daily database backup (install_app.sh runs this every night at 03:15 server time).
# Copies instance/xkelet0n.db safely, even while the site is running,
# into ~/backups/ and keeps the last 14 days.
# Run it by hand any time:  bash ~/xkelet0n/deploy/backup_db.sh
set -euo pipefail
APP_DIR="$(cd "$(dirname "$0")/.." && pwd)"
BACKUP_DIR="$HOME/backups"
KEEP_DAYS=14      # ✏️ how many days of backups to keep
mkdir -p "$BACKUP_DIR"
STAMP="$(date +%Y-%m-%d_%H%M)"
sqlite3 "$APP_DIR/instance/xkelet0n.db" ".backup '$BACKUP_DIR/xkelet0n_$STAMP.db'"
find "$BACKUP_DIR" -name 'xkelet0n_*.db' -mtime +"$KEEP_DAYS" -delete
echo "Backed up to $BACKUP_DIR/xkelet0n_$STAMP.db"
