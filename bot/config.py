import os
from datetime import time
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

IST = ZoneInfo("Asia/Kolkata")
ROOT = Path(__file__).resolve().parent.parent


def _load_env(path):
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


def hhmm(s):
    h, m = s.split(":")
    return time(int(h), int(m))


def load(path=None):
    _load_env(ROOT / ".env")
    cfg = yaml.safe_load(open(path or ROOT / "config.yaml"))
    wl = ROOT / cfg["watchlist"]
    cfg["symbols"] = [l.strip() for l in wl.read_text().splitlines()
                      if l.strip() and not l.startswith("#")]
    cfg["kite_api_key"] = os.environ.get("KITE_API_KEY", "")
    cfg["kite_api_secret"] = os.environ.get("KITE_API_SECRET", "")
    cfg["dash_user"] = os.environ.get("DASHBOARD_USER", "admin")
    cfg["dash_password"] = os.environ.get("DASHBOARD_PASSWORD", "change-me")
    if cfg["mode"] == "live" and cfg["data_source"] != "kite":
        raise SystemExit("Live mode needs data_source: kite (real-time data).")
    return cfg
