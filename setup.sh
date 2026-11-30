#!/usr/bin/env bash
# One-command install on a fresh Ubuntu server:   bash setup.sh
set -e
cd "$(dirname "$0")"
DIR="$(pwd)"
echo "== NSE AutoTrader setup =="

sudo apt-get update -qq && sudo apt-get install -y -qq python3-venv >/dev/null
sudo timedatectl set-timezone Asia/Kolkata || true
python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt

if [ ! -f .env ]; then
  read -rp "Kite API key: " K
  read -rp "Kite API secret: " S
  read -rsp "Choose a dashboard password: " P; echo
  printf "KITE_API_KEY=%s\nKITE_API_SECRET=%s\nDASHBOARD_USER=admin\nDASHBOARD_PASSWORD=%s\n" "$K" "$S" "$P" > .env
  chmod 600 .env
fi

sudo tee /etc/systemd/system/autotrader.service >/dev/null <<EOF
[Unit]
Description=NSE AutoTrader
After=network-online.target
[Service]
User=$(whoami)
WorkingDirectory=$DIR
ExecStart=$DIR/.venv/bin/python run.py
Restart=always
RestartSec=10
Environment=TZ=Asia/Kolkata
[Install]
WantedBy=multi-user.target
EOF
# Auto-update from GitHub every weekday at 08:30 IST (before market open)
sudo tee /etc/systemd/system/autotrader-update.service >/dev/null <<EOF
[Unit]
Description=Pull NSE AutoTrader updates from GitHub
[Service]
Type=oneshot
User=$(whoami)
WorkingDirectory=$DIR
ExecStart=/bin/bash $DIR/update.sh
EOF
sudo tee /etc/systemd/system/autotrader-update.timer >/dev/null <<EOF
[Unit]
Description=Daily NSE AutoTrader update
[Timer]
OnCalendar=Mon..Fri 08:30 Asia/Kolkata
Persistent=true
[Install]
WantedBy=timers.target
EOF
# allow the update job to restart the bot without a password
echo "$(whoami) ALL=(ALL) NOPASSWD: /bin/systemctl restart autotrader, /usr/bin/systemctl restart autotrader" \
  | sudo tee /etc/sudoers.d/autotrader >/dev/null

sudo systemctl daemon-reload
sudo systemctl enable --now autotrader autotrader-update.timer

IP=$(curl -s https://checkip.amazonaws.com || echo YOUR_IP)
echo
echo "Done. Dashboard:      http://$IP:8000   (user: admin)"
echo "Kite redirect URL:    http://$IP:8000/kite/callback"
echo "Whitelist this IP in developers.kite.trade:  $IP"
echo "Logs:                 journalctl -u autotrader -f"
