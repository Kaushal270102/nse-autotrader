"""Daily swing paper-trading run. Built for GitHub Actions (free, no server needed).

Each weekday near the close it:
  1. checks open paper trades against the daily candles (stop / target / time exit)
  2. runs the swing scan (with the NIFTY 50 trend filter) and opens new paper trades
  3. writes DASHBOARD.md, a page you open in the GitHub app

    python paper_daily.py
"""
import os
from datetime import datetime
from pathlib import Path

import pandas as pd

from backtest import sim_exit
from bot import config, risk
from bot.config import IST
from bot.data import YahooData
from bot.db import DB
from bot.html_dashboard import backtest_summary, render
from bot.strategies import Signal, market_ok, swing_signal

ROOT = Path(__file__).resolve().parent
cfg = config.load()
c = cfg["swing"]
db = DB(ROOT / "paper" / "trader.db")
data = YahooData()
now = datetime.now(IST)
today = now.date()


def pnl(t, px):
    sign = 1 if t["side"] == "BUY" else -1
    return round((px - t["entry"]) * t["qty"] * sign - cfg["costs_pct"]["swing"] / 100 * t["entry"] * t["qty"], 2)


daily = {}


def get_daily(sym):
    if sym not in daily:
        try:
            daily[sym] = data.daily(sym, days=400)
        except Exception as e:
            db.log(f"{sym}: data error {e}", "warn", now)
            daily[sym] = None
    return daily[sym]


# ---------- 1. manage open trades ----------
for t in db.open_trades("swing"):
    d = get_daily(t["symbol"])
    if d is None:
        continue
    entry_day = datetime.fromisoformat(t["entry_ts"]).date()
    after = d[d.index.date > entry_day]
    sig = Signal("swing", t["symbol"], t["side"], t["entry"], t["stop"], t["target"])
    px, reason, ts = sim_exit(sig, after, max_bars=c["max_hold_days"])
    if px is not None and reason != "end of data":
        p = pnl(t, px)
        db.q("UPDATE trades SET exit=?, exit_ts=?, exit_reason=?, pnl=?, status='closed' WHERE id=?",
             (round(px, 2), ts.isoformat(timespec="seconds"), reason, p, t["id"]))
        db.log(f"EXIT {t['symbol']} @ {px:.2f} ({reason}) P&L ₹{p:,.0f}", "trade", now)

# ---------- 2. scan ----------
idx = data.index_daily(days=400)
market_open_today = idx is not None and idx.index[-1].date() == today and today.isoformat() not in (cfg.get("holidays") or [])
mkt = market_ok(idx)
scan_note = ""
if os.environ.get("NO_SCAN") == "true":
    scan_note = "Test run: scan skipped."
elif not market_open_today:
    scan_note = "Market closed today: no scan."
elif c.get("market_filter", True) and not mkt:
    scan_note = "NIFTY 50 below its 50-day average: no new buys today."
    db.log(scan_note, "info", now)
elif db.get("scan_day") == today.isoformat():
    scan_note = "Already scanned today."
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
                                 cfg["limits"]["max_capital_per_trade_pct"])
        ok, why = risk.check(s, qty, cfg, db, today.isoformat(), now.time(), db.realized_pnl(today.isoformat()))
        ts = now.isoformat(timespec="seconds")
        db.q("INSERT INTO signals(ts,style,symbol,side,entry,stop,target,qty,status,note) VALUES(?,?,?,?,?,?,?,?,?,?)",
             (ts, "swing", sym, s.side, s.entry, s.stop, s.target, qty, "TAKEN" if ok else "BLOCKED", s.note if ok else why))
        if ok:
            db.q("INSERT INTO trades(style,symbol,side,qty,entry,stop,target,entry_ts,status,broker_ref) VALUES(?,?,?,?,?,?,?,?,?,?)",
                 ("swing", sym, s.side, qty, s.entry, s.stop, s.target, ts, "open", "paper"))
            db.log(f"BUY {qty} {sym} @ {s.entry:.2f} stop {s.stop:.2f} target {s.target:.2f}", "trade", now)
    scan_note = f"Scanned {len(cfg['symbols'])} stocks: {found} signal(s)."
    db.log(scan_note, "info", now)

# ---------- 3. dashboard ----------
def inr(x):
    return f"₹{x:,.0f}" if x >= 0 else f"−₹{abs(x):,.0f}"


open_t = db.open_trades("swing")
open_data = []
closed = db.rows("SELECT * FROM trades WHERE status='closed' ORDER BY exit_ts DESC")
unreal = 0.0
open_rows = []
for t in open_t:
    d = get_daily(t["symbol"])
    ltp = float(d["close"].iloc[-1]) if d is not None else t["entry"]
    u = pnl(t, ltp)
    unreal += u
    held = len(d[d.index.date > datetime.fromisoformat(t["entry_ts"]).date()]) if d is not None else 0
    open_data.append({"sym": t["symbol"], "qty": t["qty"], "entry": t["entry"], "ltp": ltp, "stop": t["stop"],
                      "target": t["target"], "days": held, "max_days": c["max_hold_days"], "pnl": u})
    open_rows.append(f"| **{t['symbol']}** | {t['qty']} | {t['entry']:.2f} | {ltp:.2f} | {t['stop']:.2f} | {t['target']:.2f} | {held}/{c['max_hold_days']} | {inr(u)} |")

real = sum(t["pnl"] for t in closed)
wins = sum(1 for t in closed if t["pnl"] > 0)
sigs = db.rows("SELECT * FROM signals WHERE ts LIKE ? ORDER BY ts", (f"{today}%",))

md = [f"# NSE AutoTrader · Paper dashboard",
      f"_Updated {now:%d %b %Y, %H:%M} IST · Swing strategy · fake money_\n",
      f"**{scan_note}** NIFTY 50 trend: {'🟢 up' if mkt else '🔴 down'}\n",
      "| Total P&L | Booked | Open (unbooked) | Closed trades | Win rate | Open positions |",
      "|---|---|---|---|---|---|",
      f"| **{inr(real + unreal)}** | {inr(real)} | {inr(unreal)} | {len(closed)} | {f'{wins/len(closed)*100:.0f}%' if closed else '–'} | {len(open_t)}/{c['max_open_positions']} |\n",
      "## Open positions"]
md += (["| Stock | Qty | Bought | Now | Stop | Target | Days | P&L |", "|---|---|---|---|---|---|---|---|"] + open_rows) if open_rows else ["_None_"]
md += ["", "## Today's signals"]
md += (["| Stock | Price | Stop | Target | Qty | Result | Why |", "|---|---|---|---|---|---|---|"] +
       [f"| **{s['symbol']}** | {s['entry']:.2f} | {s['stop']:.2f} | {s['target']:.2f} | {s['qty']} | {s['status']} | {s['note']} |" for s in sigs]) if sigs else ["_None_"]
md += ["", "## Closed trades"]
md += (["| Closed | Stock | Bought | Sold | Reason | P&L |", "|---|---|---|---|---|---|"] +
       [f"| {t['exit_ts'][:10]} | **{t['symbol']}** | {t['entry']:.2f} | {t['exit']:.2f} | {t['exit_reason']} | {inr(t['pnl'])} |" for t in closed[:30]]) if closed else ["_None yet_"]
md += ["", f"<sub>Rules: buy NIFTY 50 stocks breaking a 20-day high with high volume, only when NIFTY 50 is above its 50-day average. "
       f"Stop 3× ATR, target 2R, max {c['max_hold_days']} days, ₹{c['risk_per_trade']:,} risk per trade. "
       "Prices from Yahoo Finance (may be delayed). P&L includes estimated charges. Not investment advice.</sub>"]
(ROOT / "DASHBOARD.md").write_text("\n".join(md) + "\n")

# ---------- 4. HTML dashboard ----------
cum, curve = 0.0, []
for t in sorted(closed, key=lambda r: r["exit_ts"]):
    cum += t["pnl"]
    curve.append([datetime.fromisoformat(t["exit_ts"]).strftime("%d %b %y"), round(cum)])
n_trades = len(closed) + len(open_t)
total = real + unreal
title = (f"Paper P&L {inr(total)} after {n_trades} trade{'s' if n_trades != 1 else ''}" if n_trades
         else "No paper trades yet. The bot scans every weekday at 2:45 PM.")
html = render({
    "title": title, "updated": f"{now:%d %b %Y, %H:%M} IST", "trend": bool(mkt), "note": scan_note,
    "note_signals": "No signals today." if market_open_today else "Market closed today.",
    "kpi": {"total": total, "booked": real, "open": unreal, "closed": len(closed),
            "winrate": f"{wins/len(closed)*100:.0f}%" if closed else "–", "positions": len(open_t),
            "max_positions": c["max_open_positions"], "risk": c["risk_per_trade"]},
    "open": open_data,
    "signals": [{"sym": s["symbol"], "price": s["entry"], "stop": s["stop"], "target": s["target"], "qty": s["qty"],
                 "status": s["status"], "why": s["note"]} for s in sigs],
    "closed": [{"date": t["exit_ts"][:10], "sym": t["symbol"], "entry": t["entry"], "exit": t["exit"],
                "reason": t["exit_reason"], "pnl": t["pnl"]} for t in closed[:50]],
    "paper_curve": curve,
    "bt": backtest_summary(ROOT / "paper" / "backtest_swing.csv"),
    "rules": (f"Buy NIFTY 50 stocks that close above their 20-day high on 1.5x normal volume, only when NIFTY 50 is above "
              f"its 50-day average. Stop at 3x ATR below entry, target 2x the risk, exit after {c['max_hold_days']} days. "
              f"Rs {c['risk_per_trade']:,} risk per trade, max {c['max_open_positions']} positions. Prices from Yahoo Finance "
              "(may be delayed). P&L includes estimated charges. Not investment advice."),
})
(ROOT / "docs").mkdir(exist_ok=True)
(ROOT / "docs" / "index.html").write_text(html)
print("\n".join(md))
