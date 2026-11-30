"""Near-close bot (India: "2:45 PM bot"). One swing paper-trading run near the close.

    MARKET=in python paper_daily.py     # India (default)
    MARKET=us python paper_daily.py     # US

  1. checks open paper trades against daily candles (stop / target / time exit)
  2. runs the swing scan (with the index trend filter) and opens new paper trades
  3. rewrites that market's dashboard
"""
import os
from datetime import datetime

from backtest import sim_exit
from bot import config, risk
from bot.data import YahooData
from bot.markets import market_cfg
from bot.report import open_db, pnl_of, write_reports
from bot.strategies import Signal, market_ok, swing_signal

m, cfg = market_cfg(config.load(), os.environ.get("MARKET", "in"))
c = cfg["swing"]
db = open_db(m["files"]["close"])
data = YahooData(m["suffix"], m["index"], m["zone"])
now = datetime.now(m["zone"])
today = now.date()
daily = {}


def get_daily(sym):
    if sym not in daily:
        try:
            daily[sym] = data.daily(sym, days=400)
        except Exception as e:
            db.log(f"{sym}: data error {e}", "warn", now)
            daily[sym] = None
    return daily[sym]


# 1. manage open trades
for t in db.open_trades("swing"):
    d = get_daily(t["symbol"])
    if d is None:
        continue
    after = d[d.index.date > datetime.fromisoformat(t["entry_ts"]).date()]
    px, reason, ts = sim_exit(Signal("swing", t["symbol"], t["side"], t["entry"], t["stop"], t["target"]),
                              after, max_bars=c["max_hold_days"])
    if px is not None and reason != "end of data":
        p = pnl_of(t, px, cfg)
        db.q("UPDATE trades SET exit=?, exit_ts=?, exit_reason=?, pnl=?, status='closed' WHERE id=?",
             (round(px, 2), ts.isoformat(timespec="seconds"), reason, p, t["id"]))
        db.log(f"SELL {t['symbol']} @ {px:.2f} ({reason}) P&L {p:,.2f}", "trade", now)

# 2. scan
idx = data.index_daily(days=400)
market_open_today = idx is not None and idx.index[-1].date() == today and today.isoformat() not in (cfg.get("holidays") or [])
mkt = market_ok(idx)
if os.environ.get("NO_SCAN") == "true":
    note = "Test run: scan skipped."
elif not market_open_today:
    note = "Market closed today: no scan."
elif c.get("market_filter", True) and not mkt:
    note = f"{m['index_name']} below its 50-day average: no buying today."
elif db.get("scan_day") == today.isoformat():
    note = db.get("last_note", "Already scanned today.")
else:
    db.set("scan_day", today.isoformat())
    found = 0
    for sym in cfg["symbols"]:
        d = get_daily(sym)
        if d is None or d.index[-1].date() != today:
            continue
        s = swing_signal(sym, d, c)
        if not s:
            continue
        found += 1
        qty = risk.position_size(s.entry, s.stop, c["risk_per_trade"], cfg["capital"],
                                 cfg["limits"]["max_capital_per_trade_pct"], m["fractional"])
        ok, why = risk.check(s, qty, cfg, db, today.isoformat(), now.time(), db.realized_pnl(today.isoformat()))
        ts = now.isoformat(timespec="seconds")
        db.q("INSERT INTO signals(ts,style,symbol,side,entry,stop,target,qty,status,note) VALUES(?,?,?,?,?,?,?,?,?,?)",
             (ts, "swing", sym, s.side, s.entry, s.stop, s.target, qty, "TAKEN" if ok else "BLOCKED", s.note if ok else why))
        if ok:
            db.q("INSERT INTO trades(style,symbol,side,qty,entry,stop,target,entry_ts,status,broker_ref) VALUES(?,?,?,?,?,?,?,?,?,?)",
                 ("swing", sym, s.side, qty, s.entry, s.stop, s.target, ts, "open", "paper"))
            db.log(f"BUY {qty} {sym} @ {s.entry:.2f} stop {s.stop:.2f} target {s.target:.2f}", "trade", now)
    note = f"Scanned {len(cfg['symbols'])} stocks at {now:%H:%M}: {found} signal(s)."
db.set("last_note", note)
db.set("last_run", f"{now:%d %b %H:%M}")
print(f"[{m['name']}] {note}")

# 3. dashboard
write_reports(cfg, now, trend=bool(mkt), m=m)
