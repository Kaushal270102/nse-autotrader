"""Stock analysis page per market (docs/<market>/scanner.html).

For every stock: price, today's move, gap to its 20-day high, volume vs normal, trend, status,
a 3-month chart, and the exact trade plan the bots would follow. Rebuilt on every bot run
(every 15 minutes during the market day), so the page is at most ~15 minutes old.
"""
import json
from datetime import datetime

import pandas as pd

from .config import ROOT


def _download(symbols, suffix, tz, period="150d", interval="1d"):
    import yfinance as yf
    raw = yf.download([s + suffix for s in symbols], period=period, interval=interval, group_by="ticker",
                      auto_adjust=False, progress=False, threads=True)
    out = {}
    for s in symbols:
        try:
            d = raw[s + suffix] if isinstance(raw.columns, pd.MultiIndex) else raw
        except KeyError:
            continue
        d = d.dropna(how="all")
        if d.empty:
            continue
        d = d.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]]
        d = d.dropna(subset=["close"])  # Yahoo sometimes adds an empty row for a day that hasn't traded yet
        d.index = d.index.tz_convert(tz) if d.index.tz else d.index.tz_localize(tz)
        out[s] = d
    return out


def _levels(d, today):
    """Split into completed days + 'now' (today's live candle, or the last close if today hasn't traded)."""
    if d.index[-1].date() == today and len(d) > 1:
        done, now = d.iloc[:-1], d.iloc[-1]
        live = True
    else:
        done, now = d.iloc[:-1], d.iloc[-1]
        live = False
    if len(done) < 55:
        return None
    ltp = float(now["close"])
    hh20 = float(done["high"].iloc[-20:].max())
    ma50 = (float(done["close"].iloc[-49:].sum()) + ltp) / 50
    vavg = float(done["volume"].iloc[-20:].mean())
    t = pd.concat([done.iloc[-14:], now.to_frame().T])
    prev = t["close"].shift(1)
    tr = pd.concat([t["high"] - t["low"], (t["high"] - prev).abs(), (t["low"] - prev).abs()], axis=1).max(axis=1).iloc[1:]
    closes = list(done["close"].iloc[-63:]) + [ltp]
    allc = pd.Series(list(done["close"]) + [ltp])
    ma = allc.rolling(50).mean().iloc[-len(closes):]
    return {"ltp": ltp, "prev": float(done["close"].iloc[-1]), "hh20": hh20, "ma50": ma50, "atr": float(tr.mean()),
            "vol": float(now["volume"]), "vavg": vavg, "live": live,
            "dates": [x.strftime("%d %b") for x in done.index[-63:]] + ["Now" if live else now.name.strftime("%d %b")],
            "closes": [round(float(x), 2) for x in closes], "ma": [None if pd.isna(x) else round(float(x), 2) for x in ma]}


def build(m, cfg, now=None):
    from .risk import position_size
    tz = m["zone"]
    now = now or datetime.now(tz)
    today = now.date()
    c = cfg["swing"]
    daily = _download(cfg["symbols"] + [], m["suffix"], tz)
    idx = _download([m["index"]], "", tz).get(m["index"])
    rows = []
    for sym in cfg["symbols"]:
        d = daily.get(sym)
        L = _levels(d, today) if d is not None and len(d) > 60 else None
        if not L:
            continue
        ltp, hh20 = L["ltp"], L["hh20"]
        gap = (hh20 - ltp) / ltp * 100
        volx = L["vol"] / L["vavg"] if L["vavg"] else 0
        if ltp <= L["ma50"]:
            st = "down"
        elif ltp > hh20:
            st = "sig" if volx >= c["min_volume_ratio"] else "vol"
        elif gap <= 2:
            st = "near"
        else:
            st = "watch"
        entry = ltp if st in ("sig", "vol") else max(hh20, ltp)
        stop = entry - c["atr_stop_mult"] * L["atr"]
        target = entry + c["target_r"] * (entry - stop)
        qty = position_size(entry, stop, c["risk_per_trade"], cfg["capital"], cfg["limits"]["max_capital_per_trade_pct"], m["fractional"])
        cost = cfg["costs_pct"]["swing"] / 100 * entry * qty + cfg.get("costs_flat_per_trade", 0)
        rows.append({"sym": sym, "ltp": round(ltp, 2), "day": round((ltp - L["prev"]) / L["prev"] * 100, 2), "st": st,
                     "gap": round(gap, 2), "volx": round(volx, 2), "hh20": round(hh20, 2), "ma50": round(L["ma50"], 2),
                     "atr": round(L["atr"], 2), "entry": round(entry, 2), "stop": round(stop, 2), "target": round(target, 2),
                     "qty": qty, "invest": round(qty * entry, 2), "gain": round(qty * (target - entry) - cost, 2),
                     "loss": round(qty * (entry - stop) + cost, 2), "dates": L["dates"], "closes": L["closes"], "ma": L["ma"]})
    index = None
    if idx is not None and len(idx) > 55:
        I = _levels(idx, today)
        if I:
            index = {"price": round(I["ltp"], 2), "chg": round((I["ltp"] - I["prev"]) / I["prev"] * 100, 2),
                     "ma50": round(I["ma50"], 2), "up": I["ltp"] > I["ma50"], "live": I["live"],
                     "closes": I["closes"][-40:], "dates": I["dates"][-40:]}
    tzname = "IST" if m["key"] == "in" else "New York"
    per_stock = cfg["capital"] * cfg["limits"]["max_capital_per_trade_pct"] / 100
    data = {"market": m["key"], "name": m["name"], "cur": m["cur"], "tz": m["tz"], "tzname": tzname,
            "updated": f"{now:%d %b %Y, %H:%M} {tzname}", "open": m["open"], "close": m["close"],
            "index_name": m["index_name"], "index": index, "rows": rows, "capital": cfg["capital"],
            "risk": c["risk_per_trade"], "per_stock": round(per_stock, 2), "close_scan": m["close_scan"],
            "close_label": m["close_label"], "allday_from": m["allday_from"], "allday_until": m["allday_until"],
            "fractional": m["fractional"], "max_days": c["max_hold_days"]}
    from .scanner_page import render
    out = ROOT / "docs" / m["key"] / "scanner.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(data))
    return len(rows)
