#!/usr/bin/env bash
# =====================================================================
#  STEP 2 — install the website.  Run as the "deploy" user, from inside
#  the project folder, with your domain name:
#      cd ~/xkelet0n
#      bash deploy/install_app.sh yourdomain.in
#
#  What it does:
#    1. creates the Python virtual environment and installs the packages
#    2. sets up the website as a service (starts on boot, restarts on crash)
#    3. sets up Nginx for your domain (with 45 MB uploads allowed)
#    4. adds a daily automatic database backup (kept for 14 days)
#  Safe to run again — e.g. after uploading a new version of the site.
# =====================================================================
set -euo pipefail

DOMAIN="${1:-}"
if [[ -z "$DOMAIN" ]]; then
    echo "Usage:  bash deploy/install_app.sh yourdomain.in   (without www, without https://)"; exit 1
fi
DOMAIN="${DOMAIN#https://}"; DOMAIN="${DOMAIN#http://}"; DOMAIN="${DOMAIN#www.}"; DOMAIN="${DOMAIN%/}"

APP_DIR="$(cd "$(dirname "$0")/.." && pwd)"
APP_USER="$(whoami)"
if [[ "$APP_USER" == "root" ]]; then
    echo "Run this as the 'deploy' user, not root (log in with: ssh deploy@<server-ip>)."; exit 1
fi
if [[ ! -f "$APP_DIR/app.py" ]]; then
    echo "Can't find app.py in $APP_DIR — run this from inside the project folder."; exit 1
fi
echo "Installing from $APP_DIR for https://$DOMAIN as user $APP_USER"

echo "==> 1/5  Python packages…"
[[ -d "$APP_DIR/venv" ]] || python3 -m venv "$APP_DIR/venv"
"$APP_DIR/venv/bin/pip" install -q --upgrade pip
"$APP_DIR/venv/bin/pip" install -q -r "$APP_DIR/requirements.txt"
mkdir -p "$APP_DIR/instance" "$APP_DIR/static/uploads/photos" "$APP_DIR/static/uploads/thumbs"

echo "==> 2/5  Website service…"
sed -e "s#__USER__#$APP_USER#g" -e "s#__APP_DIR__#$APP_DIR#g" \
    "$APP_DIR/deploy/xkelet0n.service" | sudo tee /etc/systemd/system/xkelet0n.service >/dev/null
sudo systemctl daemon-reload
sudo systemctl enable xkelet0n >/dev/null
sudo systemctl restart xkelet0n

echo "==> 3/5  Nginx…"
NGINX_FILE=/etc/nginx/sites-available/xkelet0n
if sudo grep -q "managed by Certbot" "$NGINX_FILE" 2>/dev/null; then
    echo "     (https is already set up — leaving the Nginx file as it is)"
else
    sed -e "s#__DOMAIN__#$DOMAIN#g" -e "s#__APP_DIR__#$APP_DIR#g" \
        "$APP_DIR/deploy/nginx-xkelet0n.conf" | sudo tee "$NGINX_FILE" >/dev/null
    sudo ln -sf "$NGINX_FILE" /etc/nginx/sites-enabled/xkelet0n
    sudo rm -f /etc/nginx/sites-enabled/default
fi
sudo nginx -t
sudo systemctl reload nginx

echo "==> 4/5  Daily database backup…"
chmod +x "$APP_DIR/deploy/backup_db.sh"
CRON_LINE="15 3 * * * $APP_DIR/deploy/backup_db.sh >/dev/null 2>&1"
EXISTING_CRON="$(crontab -l 2>/dev/null || true)"          # empty on a fresh server
OTHER_JOBS="$(grep -v 'deploy/backup_db.sh' <<<"$EXISTING_CRON" || true)"
printf '%s\n%s\n' "$OTHER_JOBS" "$CRON_LINE" | sed '/^$/d' | crontab -

echo "==> 5/5  Checking the site responds…"
sleep 2
if curl -fsS -o /dev/null -H "Host: $DOMAIN" http://127.0.0.1/login; then
    echo "     OK — the site is running."
else
    echo "     The site didn't answer. See the log:  sudo journalctl -u xkelet0n -n 50"
fi

cat <<EOF

========================================================
 Website installed.
 Next:
  1. If you haven't yet, point your domain at this server (A records).
  2. Turn on https:
       sudo certbot --nginx -d $DOMAIN -d www.$DOMAIN
  3. Create your admin login:
       cd $APP_DIR && venv/bin/flask --app app create-admin
========================================================
EOF
