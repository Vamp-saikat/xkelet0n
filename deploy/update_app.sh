#!/usr/bin/env bash
# =====================================================================
#  Update the live site with a new version of the code.
#  1. On your PC, run deploy\make_upload_zip.ps1 -CodeOnly  → xkelet0n_upload.zip
#  2. Upload it:   scp xkelet0n_upload.zip deploy@<server-ip>:~
#  3. On the server:
#       bash ~/xkelet0n/deploy/update_app.sh ~/xkelet0n_upload.zip
#
#  Your live database (accounts, photos, trips) and uploaded photos are
#  NEVER touched: instance/, static/uploads/ and venv/ are kept as they are.
#  A database backup is taken first, just in case.
# =====================================================================
set -euo pipefail
ZIP="${1:-}"
APP_DIR="$(cd "$(dirname "$0")/.." && pwd)"
if [[ -z "$ZIP" || ! -f "$ZIP" ]]; then
    echo "Usage:  bash deploy/update_app.sh ~/xkelet0n_upload.zip"; exit 1
fi

echo "==> Backing up the database first…"
bash "$APP_DIR/deploy/backup_db.sh"

echo "==> Unpacking the new version…"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
unzip -q "$ZIP" -d "$TMP"
SRC="$(dirname "$(find "$TMP" -maxdepth 3 -name app.py | head -1)")"
if [[ ! -f "$SRC/app.py" ]]; then echo "That zip doesn't contain the site (no app.py)."; exit 1; fi

echo "==> Copying code (keeping your database, uploads and venv)…"
rsync -a --delete \
    --exclude 'instance/' --exclude 'static/uploads/' --exclude 'venv/' --exclude '.venv/' \
    --exclude '__pycache__/' \
    "$SRC/" "$APP_DIR/"

echo "==> Installing any new packages and restarting…"
"$APP_DIR/venv/bin/pip" install -q -r "$APP_DIR/requirements.txt"
sudo systemctl restart xkelet0n
sleep 2
systemctl is-active --quiet xkelet0n && echo "Done — the new version is live." \
    || echo "The site didn't start. See:  sudo journalctl -u xkelet0n -n 50"
