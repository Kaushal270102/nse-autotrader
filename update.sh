#!/usr/bin/env bash
# Pull the latest code from GitHub and restart the bot if anything changed.
# Runs automatically at 08:30 IST on weekdays (set up by setup.sh).
set -e
cd "$(dirname "$0")"
OLD=$(git rev-parse HEAD)
git pull --ff-only -q
NEW=$(git rev-parse HEAD)
if [ "$OLD" != "$NEW" ]; then
  .venv/bin/pip install -q -r requirements.txt
  sudo systemctl restart autotrader
  echo "Updated $OLD -> $NEW and restarted"
else
  echo "Already up to date"
fi
