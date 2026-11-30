"""Shared paper-trading helpers and the per-market report (dashboard HTML + markdown + widget JSON)."""
import json
import os
from datetime import datetime
from pathlib import Path

import pandas as pd

from .config import ROOT
from .db import DB

PAPER = Path(os.environ.get("PAPER_DIR", ROOT / "paper"))

# Realistic portfolio backtests (max 3 stocks, 1% risk per trade, all charges)
BACKTEST = {
    "in": {"period": "Dec 2023 – Nov 2026, ₹20,000", "rows": [
        {"name": "2:45 PM bot", "trades": 90, "win": "46%", "pnl": -1637, "peryr": "−2.7%"},
        {"name": "All-day bot", "trades": 105, "win": "42%", "pnl": -394, "peryr": "−0.7%"}],
        "warn": "With this money, both bots <b>lost money</b> in the 3-year backtest, mainly because the ₹16 fee on every sale eats small profits. Treat this as practice, not income."},
    "us": {"period": "Sep 2023 – Nov 2026, $216.71 (= ₹20,000)", "rows": [
        {"name": "Near-close bot", "trades": 110, "win": "59%", "pnl": 70.4, "peryr": "+10.9%"},
        {"name": "All-day bot", "trades": 116, "win": "49%", "pnl": 9.6, "peryr": "+1.5%"}],
        "warn": "The near-close bot did better in the US (no per-trade fees, fractional shares), but still less than simply holding the S&amp;P 500 (+18%/yr), and the test used today's biggest companies, which flatters it."},
}


def pnl_of(t, px, cfg):
    sign = 1 if t["side"] == "BUY" else -1
    gross = (px - t["entry"]) * t["qty"] * sign
    return round(gross - cfg["costs_pct"]["swing"] / 100 * t["entry"] * t["qty"] - cfg.get("costs_flat_per_trade", 0), 2)


def open_db(file):
    PAPER.mkdir(parents=True, exist_ok=True)
    return DB(PAPER / file)


def last_prices(symbols, suffix=".NS"):
    if not symbols:
        return {}
    import yfinance as yf
    out = {}
    for s in set(symbols):
        try:
            h = yf.Ticker(s + suffix).history(period="5d", interval="1d")
            if not h.empty:
                out[s] = float(h["Close"].iloc[-1])
        except Exception:
            pass
    return out


def money(x, cur="₹"):
    dec = 2 if cur == "$" else 0
    s = f"{cur}{abs(x):,.{dec}f}"
    return s if x >= 0 else "−" + s


inr = money  # backwards compatible name


def write_reports(cfg, now=None, trend=None, m=None):
    from .html_dashboard import render
    if m is None:
        from .markets import market_cfg
        m, cfg = market_cfg(cfg, "in")
    cur = m["cur"]
    now = now or datetime.now(m["zone"])
    today = now.date().isoformat()
    c = cfg["swing"]
    names = {"close": m["close_label"], "allday": "All-day bot"}
    dbs = {k: (names[k], open_db(f)) for k, f in m["files"].items()}
    all_open = {k: db.open_trades("swing") for k, (n, db) in dbs.items()}
    prices = last_prices([t["symbol"] for ts in all_open.values() for t in ts], m["suffix"])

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
            curve.append([t["exit_ts"][:10], round(cum, 2)])
            closed_rows.append({"bot": name, "date": t["exit_ts"][:10], "sym": t["symbol"], "entry": t["entry"],
                                "exit": t["exit"], "reason": t["exit_reason"], "pnl": t["pnl"]})
        curves[name] = curve
    closed_rows.sort(key=lambda r: r["date"], reverse=True)

    a, b = bots
    lead = ("Both bots are level" if round(a["kpi"]["total"], 2) == round(b["kpi"]["total"], 2)
            else f"{a['name'] if a['kpi']['total'] > b['kpi']['total'] else b['name']} is ahead")
    n_tr = sum(x["kpi"]["closed"] + x["kpi"]["positions"] for x in bots)
    title = (f"{m['name']}: {lead}, {money(a['kpi']['total'], cur)} vs {money(b['kpi']['total'], cur)}" if n_tr
             else f"{m['name']}: no paper trades yet. Both bots are watching the market.")
    tzname = "IST" if m["key"] == "in" else "US Eastern"
    per_stock = cfg["capital"] * cfg["limits"]["max_capital_per_trade_pct"] / 100
    bt = BACKTEST[m["key"]]
    data = {
        "market": m["key"], "market_name": m["name"], "cur": cur, "other": "../us/" if m["key"] == "in" else "../in/",
        "other_name": "US market" if m["key"] == "in" else "India market",
        "title": title, "updated": f"{now:%d %b %Y, %H:%M} {tzname}", "trend": trend, "index_name": m["index_name"],
        "capital": cfg["capital"], "risk": c["risk_per_trade"], "bots": bots, "open": open_rows, "signals": sig_rows,
        "closed": closed_rows[:60], "curves": curves, "bt": bt["rows"], "bt_period": bt["period"], "bt_warn": bt["warn"],
        "rules": (f"Both bots trade {len(cfg['symbols'])} {m['name']} stocks with {money(cfg['capital'], cur)} of paper money, at most "
                  f"{c['max_open_positions']} stocks and {money(per_stock, cur)} per stock, risking about {money(c['risk_per_trade'], cur)} "
                  f"per trade. They buy only while the {m['index_name']} is above its 50-day average and the stock is above its own "
                  f"50-day average. The {m['close_label'].lower()} buys once a day near the close ({m['close_scan']}), stocks closing above "
                  f"their 20-day high on 1.5x volume. The all-day bot checks every 15 minutes ({m['allday_from']} to {m['allday_until']}) "
                  f"and buys the moment a stock first crosses its 20-day high. Both: stop 3x ATR, target 2x risk, sell after "
                  f"{c['max_hold_days']} trading days. Times are {tzname}. Prices from Yahoo Finance (may be delayed). "
                  f"{m['fees_note']} Not investment advice."),
    }
    out = {k: ROOT / v for k, v in m["out"].items()}
    out["html"].parent.mkdir(parents=True, exist_ok=True)
    out["html"].write_text(render(data))

    status = {"updated": f"{now:%d %b %H:%M}", "market": m["key"], "cur": cur, "capital": cfg["capital"],
              "pct": cfg["costs_pct"]["swing"], "flat": cfg.get("costs_flat_per_trade", 0), "suffix": m["suffix"], "bots": []}
    for k, (name, db) in dbs.items():
        status["bots"].append({
            "name": name, "booked": round(db.realized_pnl(""), 2), "last_run": db.get("last_run", "–"),
            "kpi": next(x["kpi"] for x in bots if x["name"] == name),
            "note": db.get("last_note", ""), "closed": len(db.rows("SELECT id FROM trades WHERE status='closed'")),
            "positions": [{"sym": t["symbol"], "qty": t["qty"], "entry": round(t["entry"], 2), "stop": round(t["stop"], 2),
                           "target": round(t["target"], 2)} for t in all_open[k]]})
    out["json"].write_text(json.dumps(status, indent=1, ensure_ascii=False))

    f = lambda x: money(x, cur)
    md = [f"# AutoTrader · {m['name']} paper dashboard", f"_Updated {data['updated']} · {f(cfg['capital'])} paper money per bot_\n",
          "| | " + " | ".join(x["name"] for x in bots) + " |", "|---|---|---|"]
    for lbl, key in [("Total P&L", "total"), ("Booked", "booked"), ("Open (unbooked)", "open"), ("Cash", "cash")]:
        md.append(f"| {lbl} | " + " | ".join(f(x["kpi"][key]) for x in bots) + " |")
    md.append("| Closed trades | " + " | ".join(str(x["kpi"]["closed"]) for x in bots) + " |")
    md.append("| Win rate | " + " | ".join(x["kpi"]["winrate"] for x in bots) + " |")
    md.append("| Open positions | " + " | ".join(f"{x['kpi']['positions']}/{x['kpi']['max']}" for x in bots) + " |")
    md.append("| Last run | " + " | ".join(f"{x['ran']}: {x['note']}" for x in bots) + " |\n")
    md.append("## Open positions")
    md += (["| Bot | Stock | Qty | Bought | Now | Stop | Target | P&L |", "|---|---|---|---|---|---|---|---|"] +
           [f"| {o['bot']} | **{o['sym']}** | {o['qty']:g} | {o['entry']:.2f} | {o['ltp']:.2f} | {o['stop']:.2f} | {o['target']:.2f} | {f(o['pnl'])} |" for o in open_rows]) if open_rows else ["_None_"]
    md.append("\n## Closed trades")
    md += (["| Bot | Closed | Stock | Bought | Sold | Reason | P&L |", "|---|---|---|---|---|---|---|"] +
           [f"| {t['bot']} | {t['date']} | **{t['sym']}** | {t['entry']:.2f} | {t['exit']:.2f} | {t['reason']} | {f(t['pnl'])} |" for t in closed_rows[:30]]) if closed_rows else ["_None yet_"]
    md.append(f"\n<sub>{data['rules']}</sub>")
    out["md"].write_text("\n".join(md) + "\n")
    try:  # stock analysis page; never let it break the bots
        from .scanner import build
        build(m, cfg, now)
    except Exception as e:
        print("scanner page failed:", e)
    write_hub()
    return data


def write_hub():
    """Overview page (docs/index.html): India and US side by side, with a combined total in rupees."""
    from .html_dashboard import render_hub
    from .markets import MARKETS
    fx = None
    try:
        import yfinance as yf
        h = yf.Ticker("USDINR=X").history(period="5d")
        fx = round(float(h["Close"].iloc[-1]), 2)
    except Exception:
        pass
    fx = fx or 92.29
    markets = []
    for key in ("in", "us"):
        p = ROOT / MARKETS[key]["out"]["json"]
        st = json.loads(p.read_text()) if p.exists() else {"bots": [], "updated": "–"}
        markets.append({"key": key, "name": MARKETS[key]["name"], "cur": MARKETS[key]["cur"], "tz": MARKETS[key]["tz"],
                        "open": MARKETS[key]["open"], "close": MARKETS[key]["close"], "index": MARKETS[key]["index_name"],
                        "capital": MARKETS[key]["capital"], "updated": st.get("updated", "–"),
                        "link": "in/" if key == "in" else "us/", "bots": st.get("bots", [])})
    (ROOT / "docs" / "index.html").write_text(render_hub({"fx": fx, "markets": markets}))
