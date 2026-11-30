"""Runs both paper bots for a whole market day inside ONE GitHub Actions job.

    MARKET=in python market_day.py   # India: ~09:25–15:20 IST
    MARKET=us python market_day.py   # US:    ~09:40–15:50 New York time

Needs just one start per day (GitHub's scheduler often runs late or skips). It then:
  * runs the all-day bot every 15 minutes during its buying hours
  * runs the near-close bot once at the market's close-scan time
  * saves results to GitHub after every run
GitHub stops any job after 6 hours, so it ends 5h50m after starting at the latest.
"""
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta

from bot.config import ROOT, hhmm
from bot.markets import MARKETS
from zoneinfo import ZoneInfo

KEY = os.environ.get("MARKET", "in")
M = MARKETS[KEY]
TZ = ZoneInfo(M["tz"])
START = datetime.now(TZ)
close_t = hhmm(M["close"])
END = min(START.replace(hour=close_t.hour, minute=close_t.minute, second=0, microsecond=0) - timedelta(minutes=10),
          START + timedelta(minutes=350))
scan_t, from_t = hhmm(M["close_scan"]), hhmm(M["allday_from"])


def sh(cmd):
    print(f"$ {cmd}", flush=True)
    return subprocess.run(cmd, shell=True, env={**os.environ, "MARKET": KEY}).returncode


def save(msg):
    sh("git add DASHBOARD*.md docs/ paper/")
    if sh("git diff --cached --quiet") != 0:
        sh(f'git commit -q -m "{msg}"')
        for _ in range(3):
            if sh("git pull -q --rebase -X theirs") == 0 and sh("git push -q") == 0:
                break
            time.sleep(5)


def run(script, label):
    now = datetime.now(TZ)
    code = sh(f"{sys.executable} {script}")
    save(f"[{M['name']}] {label} {now:%d %b %H:%M}" + ("" if code == 0 else " (error)"))


if START.weekday() >= 5:
    print("Weekend: nothing to do.")
    sys.exit(0)

# Start at most once per day. GitHub may start this job several times (backup timers, both US
# daylight-saving variants, manual runs); a marker file in the repo records that today's run began.
sh("git pull -q --rebase -X theirs")
marker = ROOT / "paper" / f"{KEY}_market_day.txt"
today = START.date().isoformat()
if marker.exists() and marker.read_text().strip() == today and os.environ.get("FORCE") != "true":
    print(f"{M['name']}: today's market day already started. Nothing to do.")
    sys.exit(0)
too_early = (datetime.combine(START.date(), from_t) - timedelta(minutes=30)).time()
if START.time() < too_early:
    print(f"{M['name']}: too early ({START:%H:%M}); a later timer will start the day.")
    sys.exit(0)
marker.parent.mkdir(exist_ok=True)
marker.write_text(today)
save(f"[{M['name']}] market day started {START:%d %b %H:%M}")

close_done = False
while True:
    now = datetime.now(TZ)
    if now >= END:
        break
    if now.time() >= from_t:
        run("paper_allday.py", "All-day bot")
    if not close_done and now.time() >= scan_t:
        run("paper_daily.py", M["close_label"])
        close_done = True
    nxt = now.replace(second=0, microsecond=0) + timedelta(minutes=15 - now.minute % 15, seconds=20)
    wait = (min(nxt, END) - datetime.now(TZ)).total_seconds()
    if wait > 0:
        time.sleep(wait)

# final pass: near-close scan if it was missed, and exit checks on the latest prices
run("paper_daily.py", f"{M['close_label']} (end of day)")
run("paper_allday.py", "All-day bot (end of day)")
print("Market day done.")
