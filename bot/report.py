"""Shared paper-trading helpers and the combined report (DASHBOARD.md + docs/index.html) for both bots."""
import os
from datetime import datetime
from pathlib import Path

import pandas as pd

from .config import IST, ROOT
from .db import DB

PAPER = Path(os.environ.get("PAPER_DIR", ROOT / "paper"))
BOTS = [("close", "2:45 PM bot", "trader.db"), ("allday", "All-day bot", "allday.db")]

# Realistic backtest, Dec 2023 – Nov 2026, ₹20,000, ₹200 risk, max 3 stocks, all charges incl. ₹16 DP fee
BACKTEST = [
    {"name": "2:45 PM bot", "trades": 90, "win": "46%", "pnl": -1637, "peryr": "−2.7%"},
    {"name": "All-day bot", "trades": 105, "win": "42%", "pnl": -394, "peryr": "−0.7%"},
]


def pnl_of(t, px, cfg):
    sign = 1 if t["side"] == "BUY" else -1
    gross = (px - t["entry"]) * t["qty"] * sign
    return round(gross - cfg["costs_pct"]["swing"] / 100 * t["entry"] * t["qty"] - cfg.get("costs_flat_per_trade", 0), 2)


def open_db(file):
    PAPER.mkdir(parents=True, exist_ok=True)
    return DB(PAPER / file)


def last_prices(symbols):
    if not symbols:
        return {}
    import yfinance as yf
    out = {}
    for s in set(symbols):
        try:
            h = yf.Ticker(s + ".NS").history(period="5d", interval="1d")
            if not h.empty:
                out[s] = float(h["Close"].iloc[-1])
        except Exception:
            pass
    return out


def inr(x):
    return f"₹{x:,.0f}" if x >= 0 else f"−₹{abs(x):,.0f}"


def write_reports(cfg, now=None, trend=None):
    from .html_dashboard import render
    now = now or datetime.now(IST)
    today = now.date().isoformat()
    c = cfg["swing"]
    dbs = {k: (name, open_db(f)) for k, name, f in BOTS}
    all_open = {k: db.open_trades("swing") for k, (n, db) in dbs.items()}
    prices = last_prices([t["symbol"] for ts in all_open.values() for t in ts])

    bots, open_rows, sig_rows, closed_rows, curves = [], [], [], [], {}
    for k, (name, db) in dbs.items():
        closed = db.rows("SELECT * FROM trades WHERE status='closed' ORDER BY exit_ts DESC")
        real = sum(t["pnl"] for t in closed)
        unreal, invested = 0.0, 0.0
        for t in all_open[k]:
            ltp = prices.get(t["symbol"], t["entry"])
            u = pnl_of(t, ltp, cfg)
            unreal += u
            invested += t["entry"] * t["qty"]
            held = max(0, int(pd.bdate_range(t["entry_ts"][:10], today).size) - 1)
            open_rows.append({"bot": name, "sym": t["symbol"], "qty": t["qty"], "entry": t["entry"], "ltp": ltp,
                              "stop": t["stop"], "target": t["target"], "days": held, "max_days": c["max_hold_days"],
                              "invest": t["entry"] * t["qty"], "pnl": u})
        wins = sum(1 for t in closed if t["pnl"] > 0)
        bots.append({"name": name, "note": db.get("last_note", "Not run yet."), "ran": db.get("last_run", "–"),
                     "kpi": {"total": real + unreal, "booked": real, "open": unreal, "closed": len(closed),
                             "winrate": f"{wins/len(closed)*100:.0f}%" if closed else "–",
                             "positions": len(all_open[k]), "max": c["max_open_positions"],
                             "cash": cfg["capital"] + real - invested}})
        for s in db.rows("SELECT * FROM signals WHERE ts LIKE ? ORDER BY ts", (f"{today}%",)):
            sig_rows.append({"bot": name, "time": s["ts"][11:16], "sym": s["symbol"], "price": s["entry"], "stop": s["stop"],
                             "target": s["target"], "qty": s["qty"], "status": s["status"], "why": s["note"]})
        cum, curve = 0.0, []
        for t in sorted(closed, key=lambda r: r["exit_ts"]):
            cum += t["pnl"]
            curve.append([t["exit_ts"][:10], round(cum)])
            closed_rows.append({"bot": name, "date": t["exit_ts"][:10], "sym": t["symbol"], "entry": t["entry"],
                                "exit": t["exit"], "reason": t["exit_reason"], "pnl": t["pnl"]})
        curves[name] = curve
    closed_rows.sort(key=lambda r: r["date"], reverse=True)

    a, b = bots
    lead = ("Both bots are level" if round(a["kpi"]["total"]) == round(b["kpi"]["total"])
            else f"{a['name'] if a['kpi']['total'] > b['kpi']['total'] else b['name']} is ahead")
    n_tr = sum(x["kpi"]["closed"] + x["kpi"]["positions"] for x in bots)
    title = (f"{lead}: {inr(a['kpi']['total'])} vs {inr(b['kpi']['total'])}" if n_tr
             else "No paper trades yet. Both bots are watching the market.")
    data = {
        "title": title, "updated": f"{now:%d %b %Y, %H:%M} IST", "trend": trend, "capital": cfg["capital"],
        "risk": c["risk_per_trade"], "bots": bots, "open": open_rows, "signals": sig_rows,
        "closed": closed_rows[:60], "curves": curves, "bt": BACKTEST,
        "rules": (f"Both bots trade NIFTY 50 stocks with ₹{cfg['capital']:,} of paper money, at most "
                  f"{c['max_open_positions']} stocks and ₹{cfg['capital']*cfg['limits']['max_capital_per_trade_pct']/100:,.0f} per stock, "
                  f"risking about ₹{c['risk_per_trade']} per trade. They buy only while NIFTY 50 is above its 50-day average and the stock "
                  "is above its own 50-day average. The 2:45 PM bot buys once a day, near the close, stocks that closed above their "
                  "20-day high on 1.5x volume. The all-day bot checks every 15 minutes (9:30 to 3:15) and buys the moment a stock first "
                  f"crosses its 20-day high. Both: stop 3x ATR, target 2x risk, sell after {c['max_hold_days']} trading days. "
                  "Prices from Yahoo Finance (may be delayed). P&L includes estimated charges and the ₹16 DP fee per sale. Not investment advice."),
    }
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs" / "index.html").write_text(render(data))

    # small file for the iPhone widget (positions + booked P&L; the widget adds live prices itself)
    import json
    status = {"updated": f"{now:%d %b %H:%M}", "capital": cfg["capital"], "pct": cfg["costs_pct"]["swing"],
              "flat": cfg.get("costs_flat_per_trade", 0), "bots": []}
    for k, (name, db) in dbs.items():
        status["bots"].append({
            "name": name, "booked": round(db.realized_pnl(""), 2), "last_run": db.get("last_run", "–"),
            "note": db.get("last_note", ""), "closed": len(db.rows("SELECT id FROM trades WHERE status='closed'")),
            "positions": [{"sym": t["symbol"], "qty": t["qty"], "entry": round(t["entry"], 2), "stop": round(t["stop"], 2),
                           "target": round(t["target"], 2)} for t in all_open[k]]})
    (ROOT / "docs" / "status.json").write_text(json.dumps(status, indent=1, ensure_ascii=False))

    md = [f"# NSE AutoTrader · Paper dashboard", f"_Updated {now:%d %b %Y, %H:%M} IST · ₹{cfg['capital']:,} paper money per bot_\n",
          "| | " + " | ".join(x["name"] for x in bots) + " |", "|---|---|---|"]
    for lbl, key in [("Total P&L", "total"), ("Booked", "booked"), ("Open (unbooked)", "open"), ("Cash", "cash")]:
        md.append(f"| {lbl} | " + " | ".join(inr(x["kpi"][key]) for x in bots) + " |")
    md.append("| Closed trades | " + " | ".join(str(x["kpi"]["closed"]) for x in bots) + " |")
    md.append("| Win rate | " + " | ".join(x["kpi"]["winrate"] for x in bots) + " |")
    md.append("| Open positions | " + " | ".join(f"{x['kpi']['positions']}/{x['kpi']['max']}" for x in bots) + " |")
    md.append("| Last run | " + " | ".join(f"{x['ran']}: {x['note']}" for x in bots) + " |\n")
    md.append("## Open positions")
    md += (["| Bot | Stock | Qty | Bought | Now | Stop | Target | P&L |", "|---|---|---|---|---|---|---|---|"] +
           [f"| {o['bot']} | **{o['sym']}** | {o['qty']} | {o['entry']:.2f} | {o['ltp']:.2f} | {o['stop']:.2f} | {o['target']:.2f} | {inr(o['pnl'])} |" for o in open_rows]) if open_rows else ["_None_"]
    md.append("\n## Closed trades")
    md += (["| Bot | Closed | Stock | Bought | Sold | Reason | P&L |", "|---|---|---|---|---|---|---|"] +
           [f"| {t['bot']} | {t['date']} | **{t['sym']}** | {t['entry']:.2f} | {t['exit']:.2f} | {t['reason']} | {inr(t['pnl'])} |" for t in closed_rows[:30]]) if closed_rows else ["_None yet_"]
    md.append(f"\n<sub>{data['rules']}</sub>")
    (ROOT / "DASHBOARD.md").write_text("\n".join(md) + "\n")
    return data
