"""Per-market settings (India / US) layered on top of config.yaml."""
import copy
from zoneinfo import ZoneInfo

from .config import ROOT

MARKETS = {
    "in": {"name": "India", "cur": "₹", "tz": "Asia/Kolkata", "suffix": ".NS", "index": "^NSEI", "index_name": "NIFTY 50",
           "watchlist": "nifty50.txt", "open": "09:15", "close": "15:30", "allday_from": "09:30", "allday_until": "15:15",
           "close_scan": "14:45", "capital": 20000, "risk": 200, "max_pct": 32.5, "costs_pct": 0.25, "flat": 16,
           "fractional": False, "files": {"close": "trader.db", "allday": "allday.db"}, "close_label": "2:45 PM bot",
           "out": {"html": "docs/in/index.html", "md": "DASHBOARD.md", "json": "docs/status.json"},
           "fees_note": "P&L includes estimated charges and the ₹16 DP fee per sale."},
    "us": {"name": "US", "cur": "$", "tz": "America/New_York", "suffix": "", "index": "^GSPC", "index_name": "S&P 500",
           "watchlist": "us100.txt", "open": "09:30", "close": "16:00", "allday_from": "09:45", "allday_until": "15:45",
           "close_scan": "15:40", "capital": 216.71, "risk": 2.17,  # = ₹20,000 at ₹92.29/$ (30 Nov 2026)
           "max_pct": 32.5, "costs_pct": 0.10, "flat": 0,
           "fractional": True, "files": {"close": "us_close.db", "allday": "us_allday.db"}, "close_label": "Near-close bot",
           "out": {"html": "docs/us/index.html", "md": "DASHBOARD_US.md", "json": "docs/us/status.json"},
           "fees_note": "$0 commission; P&L includes ~0.1% for slippage and fees. Fractional shares. Times are US Eastern."},
}


def market_cfg(cfg, key):
    """Return (market dict, cfg copy with this market's money settings applied)."""
    m = dict(MARKETS[key], key=key, zone=ZoneInfo(MARKETS[key]["tz"]))
    c = copy.deepcopy(cfg)
    c["capital"] = m["capital"]
    c["limits"]["max_capital_per_trade_pct"] = m["max_pct"]
    c["limits"]["max_daily_loss"] = 3 * m["risk"]
    c["swing"]["risk_per_trade"] = m["risk"]
    c["costs_pct"]["swing"] = m["costs_pct"]
    c["costs_flat_per_trade"] = m["flat"]
    c["symbols"] = [l.strip() for l in (ROOT / m["watchlist"]).read_text().splitlines() if l.strip() and not l.startswith("#")]
    return m, c
