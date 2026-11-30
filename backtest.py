"""Replay the strategies on past data before risking money.

    python backtest.py swing              # ~2 years of daily candles
    python backtest.py intraday           # last ~55 days of 5-minute candles
    python backtest.py swing --source yahoo

Simplifications: one position per stock at a time, no portfolio cap, fills at
candle prices (stop fills at the stop or worse on gaps), estimated charges included.
"""
import argparse
from datetime import time

import pandas as pd

from bot import config
from bot.config import hhmm
from bot.strategies import orb_signal, swing_signal, opening_range, market_ok


def get_data(cfg, source):
    if source == "yahoo":
        from bot.data import YahooData
        return YahooData()
    from bot.db import DB
    from bot.data import KiteData
    from kiteconnect import KiteConnect
    tok = DB().get("kite_token")
    if not tok:
        raise SystemExit("Log in via the dashboard first (or use --source yahoo).")
    k = KiteConnect(api_key=cfg["kite_api_key"])
    k.set_access_token(tok["token"])
    return KiteData(k)


def sim_exit(sig, bars_after, last_allowed=None, max_bars=None):
    """Walk forward until stop/target/time. Returns (exit_price, reason, exit_index)."""
    long = sig.side == "BUY"
    for n, (ts, b) in enumerate(bars_after.iterrows(), 1):
        if last_allowed and ts.time() >= last_allowed:
            return float(b["open"]), "square-off", ts
        stop_hit = b["low"] <= sig.stop if long else b["high"] >= sig.stop
        tgt_hit = b["high"] >= sig.target if long else b["low"] <= sig.target
        if stop_hit:  # if both hit in one candle, assume the worse case
            px = min(b["open"], sig.stop) if long else max(b["open"], sig.stop)
            return float(px), "stop", ts
        if tgt_hit:
            px = max(b["open"], sig.target) if long else min(b["open"], sig.target)
            return float(px), "target", ts
        if max_bars and n >= max_bars:
            return float(b["close"]), "time exit", ts
    if len(bars_after):
        return float(bars_after["close"].iloc[-1]), "end of data", bars_after.index[-1]
    return None, None, None


def record(out, sig, px, reason, ts, risk_amt, cost_pct, entry_ts):
    rps = sig.risk_per_share
    qty = int(risk_amt // rps) if rps > 0 else 0
    if qty < 1 or px is None:
        return
    sign = 1 if sig.side == "BUY" else -1
    pnl = (px - sig.entry) * qty * sign - cost_pct / 100 * sig.entry * qty
    out.append({"symbol": sig.symbol, "side": sig.side, "entry_ts": entry_ts, "exit_ts": ts,
                "entry": round(sig.entry, 2), "exit": round(px, 2), "reason": reason, "qty": qty,
                "R": round((px - sig.entry) * sign / rps, 2), "pnl": round(pnl, 2)})


def bt_swing(cfg, data, symbols):
    c = cfg["swing"]
    out = []
    idx = data.index_daily(days=800) if c.get("market_filter", True) else None
    for sym in symbols:
        d = data.daily(sym, days=800)
        if d is None or len(d) < 100:
            continue
        i = 60
        while i < len(d) - 1:
            sig = None
            if idx is None or market_ok(idx[idx.index.date <= d.index[i].date()]):
                sig = swing_signal(sym, d.iloc[: i + 1], c)
            if not sig:
                i += 1
                continue
            px, reason, ts = sim_exit(sig, d.iloc[i + 1:], max_bars=c["max_hold_days"])
            record(out, sig, px, reason, ts, c["risk_per_trade"], cfg["costs_pct"]["swing"], d.index[i])
            i = d.index.get_loc(ts) + 1 if ts is not None else len(d)
        print(f"  {sym}: done", flush=True)
    return out


def bt_intraday(cfg, data, symbols):
    c = cfg["intraday"]
    sq = hhmm(c["square_off"])
    out = []
    for sym in symbols:
        bars = data.intraday(sym, days=55)
        if bars is None or bars.empty:
            continue
        days = sorted(set(bars.index.date))
        for k, day in enumerate(days[5:], 5):
            prior = bars[(bars.index.date >= days[k - 5]) & (bars.index.date < day)]
            today = bars[bars.index.date == day]
            _, orb_end = opening_range(today, c["orb_minutes"])
            after_idx = [j for j, ts in enumerate(today.index) if ts.time() >= orb_end and ts.time() < hhmm(c["entry_until"])]
            for j in after_idx:
                window = pd.concat([prior, today.iloc[: j + 1]])
                sig = orb_signal(sym, window, c)
                if sig:
                    px, reason, ts = sim_exit(sig, today.iloc[j + 1:], last_allowed=sq)
                    record(out, sig, px, reason, ts, c["risk_per_trade"], cfg["costs_pct"]["intraday"], today.index[j])
                    break
        print(f"  {sym}: done", flush=True)
    return out


def summary(trades, label):
    if not trades:
        print(f"\n{label}: no trades.")
        return
    df = pd.DataFrame(trades).sort_values("exit_ts")
    eq = df["pnl"].cumsum()
    dd = (eq - eq.cummax()).min()
    wins = (df["pnl"] > 0).mean() * 100
    print(f"\n===== {label} backtest =====")
    print(f"Trades        : {len(df)}")
    print(f"Win rate      : {wins:.0f}%")
    print(f"Avg R / trade : {df['R'].mean():.2f}")
    print(f"Total P&L     : ₹{df['pnl'].sum():,.0f}  (after est. charges)")
    print(f"Max drawdown  : ₹{dd:,.0f}")
    print(f"Exit reasons  : {df['reason'].value_counts().to_dict()}")
    f = f"backtest_{label.lower()}.csv"
    df.to_csv(f, index=False)
    print(f"Trade list saved to {f}")
    if df["R"].mean() <= 0:
        print("⚠ Negative expectancy: do NOT go live with these settings.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("style", choices=["swing", "intraday"])
    ap.add_argument("--source", choices=["kite", "yahoo"], default=None)
    a = ap.parse_args()
    cfg = config.load()
    data = get_data(cfg, a.source or cfg["data_source"])
    fn = bt_swing if a.style == "swing" else bt_intraday
    summary(fn(cfg, data, cfg["symbols"]), a.style.capitalize())
