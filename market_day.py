"""Runs both paper bots for the whole market day inside ONE GitHub Actions job.

GitHub's scheduler often starts jobs late or skips them, so instead of 25 separate starts a day
this needs just one start (around 9:25 IST). It then:
  * runs the all-day bot every 15 minutes from 9:30 to 15:15
  * runs the 2:45 PM bot at 14:45 (and once more at the end to check exits on the latest prices)
  * saves results to GitHub after every run
GitHub stops any job after 6 hours, so it ends by 15:20 IST or 5h50m after starting, whichever is first.
"""
import subprocess
import sys
import time
from datetime import datetime, timedelta

from bot.config import IST

START = datetime.now(IST)
END = min(START.replace(hour=15, minute=20, second=0, microsecond=0), START + timedelta(minutes=350))


def sh(cmd):
    print(f"$ {cmd}", flush=True)
    return subprocess.run(cmd, shell=True).returncode


def save(msg):
    sh("git add DASHBOARD.md docs/index.html docs/status.json paper/")
    if sh("git diff --cached --quiet") != 0:
        sh(f'git commit -q -m "{msg}"')
        for _ in range(3):
            if sh("git pull -q --rebase -X theirs") == 0 and sh("git push -q") == 0:
                break
            time.sleep(5)


def run(script, label):
    now = datetime.now(IST)
    code = sh(f"{sys.executable} {script}")
    save(f"{label} {now:%d %b %H:%M}" + ("" if code == 0 else " (error)"))


if START.weekday() >= 5:
    print("Weekend: nothing to do.")
    sys.exit(0)

close_done = False
while True:
    now = datetime.now(IST)
    if now >= END:
        break
    if now.hour * 60 + now.minute >= 9 * 60 + 30:
        run("paper_allday.py", "All-day bot")
    if not close_done and now.hour * 60 + now.minute >= 14 * 60 + 45:
        run("paper_daily.py", "2:45 PM bot")
        close_done = True
    # sleep to the next quarter hour (+20 s so 5-minute candles have closed)
    nxt = (now.replace(second=0, microsecond=0) + timedelta(minutes=15 - now.minute % 15)) + timedelta(seconds=20)
    wait = (min(nxt, END) - datetime.now(IST)).total_seconds()
    if wait > 0:
        time.sleep(wait)

# final pass: catch the 2:45 scan if it was missed, and check exits on the latest prices
run("paper_daily.py", "2:45 PM bot (end of day)")
run("paper_allday.py", "All-day bot (end of day)")
print("Market day done.")
