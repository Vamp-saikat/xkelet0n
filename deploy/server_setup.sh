#!/usr/bin/env bash
# =====================================================================
#  STEP 1 — secure a brand-new Ubuntu 24.04 server.  Run ONCE, as root:
#      bash server_setup.sh
#
#  What it does:
#    1. installs security updates + the programs the site needs
#    2. creates a normal user "deploy" (the site never runs as root)
#    3. turns on automatic security updates
#    4. firewall: only SSH (22), http (80) and https (443) are open
#    5. fail2ban: blocks anyone who keeps guessing SSH passwords
#    6. 1 GB swap (extra memory for resizing big photo uploads)
#    7. SSH: turns off password logins and root login — ONLY if an
#       SSH key is already set up, so you can't lock yourself out
# =====================================================================
set -euo pipefail

APP_USER="deploy"      # ✏️ the everyday login name on the server

if [[ $EUID -ne 0 ]]; then
    echo "Run this as root:  bash server_setup.sh"; exit 1
fi

echo "==> 1/7  Updating the system and installing packages (takes a few minutes)…"
export DEBIAN_FRONTEND=noninteractive
apt-get update -q
apt-get upgrade -y -q
apt-get install -y -q python3-venv python3-pip nginx certbot python3-certbot-nginx \
    ufw fail2ban unattended-upgrades sqlite3 unzip

echo "==> 2/7  Creating the user '$APP_USER'…"
if ! id "$APP_USER" &>/dev/null; then
    adduser --disabled-password --gecos "" "$APP_USER"
    usermod -aG sudo "$APP_USER"
fi
# let the new user log in with the same SSH key(s) as root
if [[ -s /root/.ssh/authorized_keys ]]; then
    install -d -m 700 -o "$APP_USER" -g "$APP_USER" "/home/$APP_USER/.ssh"
    install -m 600 -o "$APP_USER" -g "$APP_USER" /root/.ssh/authorized_keys "/home/$APP_USER/.ssh/authorized_keys"
fi
# Nginx (user www-data) needs to read the site's photos/CSS inside /home/deploy
usermod -aG "$APP_USER" www-data
chmod 750 "/home/$APP_USER"

echo "==> 3/7  Turning on automatic security updates…"
cat > /etc/apt/apt.conf.d/20auto-upgrades <<'EOF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
EOF

echo "==> 4/7  Firewall: allowing only SSH, http and https…"
ufw allow OpenSSH
ufw allow "Nginx Full"
ufw --force enable

echo "==> 5/7  Starting fail2ban…"
systemctl enable --now fail2ban

echo "==> 6/7  Adding 1 GB of swap…"
if [[ "$(swapon --show=NAME --noheadings)" != *"/swapfile"* ]]; then
    fallocate -l 1G /swapfile
    chmod 600 /swapfile
    mkswap /swapfile
    swapon /swapfile
    grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

echo "==> 7/7  SSH hardening…"
if [[ -s "/home/$APP_USER/.ssh/authorized_keys" ]]; then
    cat > /etc/ssh/sshd_config.d/99-xkelet0n.conf <<'EOF'
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
EOF
    systemctl reload ssh || systemctl reload sshd
    SSH_NOTE="Password and root logins are now OFF. Log in as:  ssh $APP_USER@<server-ip>"
else
    SSH_NOTE="WARNING: no SSH key found, so password logins were left ON. Add an SSH key, then run this script again."
fi

echo
echo "========================================================"
echo " Server secured."
echo " $SSH_NOTE"
echo
echo " Before you log out, set a password for '$APP_USER' (needed for sudo):"
echo "     passwd $APP_USER"
echo "========================================================"
