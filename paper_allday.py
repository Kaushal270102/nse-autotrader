"""All-day bot: runs every 15 minutes during market hours.

    MARKET=in python paper_allday.py    # India (default)
    MARKET=us python paper_allday.py    # US

Buys (paper) the moment a stock first crosses its 20-day high, if yesterday it closed above its
50-day average and the index was above its own 50-day average. Same stop / target / 20-day exit
and money rules as the near-close bot.
"""
import os
from datetime import datetime

import pandas as pd
import yfinance as yf

from backtest import sim_exit
from bot import config, risk
from bot.config import hhmm
from bot.markets import market_cfg
from bot.report import open_db, pnl_of, write_reports
from bot.strategies import Signal, atr

m, cfg = market_cfg(config.load(), os.environ.get("MARKET", "in"))
c, TZ, SFX = cfg["swing"], m["zone"], m["suffix"]
db = open_db(m["files"]["allday"])
now = datetime.now(TZ)
today = now.date()


def download(symbols, period, interval):
    raw = yf.download([s + SFX for s in symbols], period=period, interval=interval, group_by="ticker",
                      auto_adjust=False, progress=False, threads=True)
    out = {}
    for s in symbols:
        try:
            d = raw[s + SFX] if isinstance(raw.columns, pd.MultiIndex) else raw
        except KeyError:
            continue
        d = d.dropna(how="all")
        if d.empty:
            continue
        d = d.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]]
        d = d.dropna(subset=["close"])  # Yahoo sometimes adds an empty row for a day that hasn't traded yet
        d.index = d.index.tz_convert(TZ) if d.index.tz else d.index.tz_localize(TZ)
        out[s] = d
    return out


raw = yf.Ticker(m["index"]).history(period="150d")
raw.index = raw.index.tz_convert(TZ)
idx = raw.rename(columns=str.lower)
open_today = idx.index[-1].date() == today and today.weekday() < 5 and today.isoformat() not in (cfg.get("holidays") or [])
done_idx = idx[idx.index.date < today]["close"]
trend = len(done_idx) >= 50 and done_idx.iloc[-1] > done_idx.iloc[-50:].mean()

# 1. manage open trades (entry day: 5-minute candles after the buy; later days: daily candles)
open_t = db.open_trades("swing")
if open_t and open_today:
    syms = [t["symbol"] for t in open_t]
    intra, daily = download(syms, "5d", "5m"), download(syms, "60d", "1d")
    for t in open_t:
        s, ent = t["symbol"], datetime.fromisoformat(t["entry_ts"])
        if s not in daily:
            continue
        d, i5 = daily[s], intra.get(s)
        first = i5[(i5.index.date == ent.date()) & (i5.index > ent)] if i5 is not None else d.iloc[0:0]
        later_days = d[d.index.date > ent.date()]
        if i5 is not None and today > ent.date():  # replace today's daily candle with intraday detail
            later_days = pd.concat([later_days[later_days.index.date < today], i5[i5.index.date == today]])
        sig = Signal("swing", s, t["side"], t["entry"], t["stop"], t["target"])
        px, reason, ts = sim_exit(sig, pd.concat([first, later_days]))
        held = len(d[d.index.date > ent.date()])
        if (px is None or reason == "end of data") and held >= c["max_hold_days"]:
            px, reason, ts = float(d["close"].iloc[-1]), "time exit", now
        if px is not None and reason != "end of data":
            p = pnl_of(t, px, cfg)
            db.q("UPDATE trades SET exit=?, exit_ts=?, exit_reason=?, pnl=?, status='closed' WHERE id=?",
                 (round(px, 2), pd.Timestamp(ts).isoformat(timespec="seconds"), reason, p, t["id"]))
            db.log(f"SELL {s} @ {px:.2f} ({reason}) P&L {p:,.2f}", "trade", now)

# 2. scan for fresh breakouts
in_window = hhmm(m["allday_from"]) <= now.time() <= hhmm(m["allday_until"])
if os.environ.get("NO_SCAN") == "true":
    note = "Test run: scan skipped."
elif not open_today:
    note = "Market closed: no scan."
elif not in_window:
    note = f"Outside buying hours ({m['allday_from']}–{m['allday_until']})."
elif not trend:
    note = f"{m['index_name']} below its 50-day average: no buying today."
else:
    seen = {r["symbol"] for r in db.rows("SELECT symbol FROM signals WHERE ts LIKE ?", (f"{today}%",))}
    daily = download(cfg["symbols"], "150d", "1d")
    found = 0
    for sym, d in daily.items():
        if sym in seen or d.index[-1].date() != today:
            continue
        done = d[d.index.date < today]
        if len(done) < 60:
            continue
        hh20, prev_close = done["high"].iloc[-20:].max(), done["close"].iloc[-1]
        ma_prev, ltp, a = done["close"].iloc[-50:].mean(), float(d["close"].iloc[-1]), float(atr(done).iloc[-1])
        if not (prev_close <= hh20 < ltp and prev_close > ma_prev):
            continue
        found += 1
        entry, stop = ltp, ltp - 3 * a
        s = Signal("swing", sym, "BUY", entry, stop, entry + 2 * (entry - stop), f"Crossed 20-day high {hh20:.2f} at {now:%H:%M}")
        qty = risk.position_size(entry, stop, c["risk_per_trade"], cfg["capital"],
                                 cfg["limits"]["max_capital_per_trade_pct"], m["fractional"])
        ok, why = risk.check(s, qty, cfg, db, today.isoformat(), now.time(), db.realized_pnl(today.isoformat()))
        ts = now.isoformat(timespec="seconds")
        db.q("INSERT INTO signals(ts,style,symbol,side,entry,stop,target,qty,status,note) VALUES(?,?,?,?,?,?,?,?,?,?)",
             (ts, "swing", sym, "BUY", entry, stop, s.target, qty, "TAKEN" if ok else "BLOCKED", s.note if ok else why))
        if ok:
            db.q("INSERT INTO trades(style,symbol,side,qty,entry,stop,target,entry_ts,status,broker_ref) VALUES(?,?,?,?,?,?,?,?,?,?)",
                 ("swing", sym, "BUY", qty, entry, stop, s.target, ts, "open", "paper"))
            db.log(f"BUY {qty} {sym} @ {entry:.2f} stop {stop:.2f} target {s.target:.2f}", "trade", now)
    note = f"Checked {len(daily)} stocks at {now:%H:%M}: {found} new breakout(s)."
db.set("last_note", note)
db.set("last_run", f"{now:%d %b %H:%M}")
print(f"[{m['name']}] {note}")

write_reports(cfg, now, trend=bool(trend), m=m)
