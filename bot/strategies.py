"""Trading rules. Pure functions: data in, Signal (or None) out. Shared by live engine and backtest."""
from dataclasses import dataclass
from datetime import time

import pandas as pd


@dataclass
class Signal:
    style: str      # intraday | swing
    symbol: str
    side: str       # BUY | SELL
    entry: float
    stop: float
    target: float
    note: str = ""

    @property
    def risk_per_share(self):
        return abs(self.entry - self.stop)


def opening_range(today, orb_minutes):
    start = time(9, 15)
    end_min = 15 + orb_minutes
    end = time(9 + end_min // 60, end_min % 60)
    orb = today[(today.index.time >= start) & (today.index.time < end)]
    return orb, end


def orb_signal(symbol, bars, cfg, now=None):
    """Opening Range Breakout.
    bars: 5-minute candles for the last few days, only CLOSED candles.
    Fires on the latest closed candle if it is the first close beyond the opening range today."""
    if bars is None or len(bars) < 10:
        return None
    day = bars.index[-1].date()
    today = bars[bars.index.date == day]
    prior = bars[bars.index.date < day]
    orb, orb_end = opening_range(today, cfg["orb_minutes"])
    after = today[today.index.time >= orb_end]
    if len(orb) < cfg["orb_minutes"] // 5 or after.empty or prior.empty:
        return None

    hi, lo = orb["high"].max(), orb["low"].min()
    if (hi - lo) / lo * 100 > cfg["max_range_pct"] or hi <= lo:
        return None
    last = after.iloc[-1]
    earlier = after.iloc[:-1]
    avg_vol = prior["volume"].mean()
    vol_ok = avg_vol > 0 and last["volume"] >= cfg["min_volume_ratio"] * avg_vol

    # Long: first candle after the range to close above the range high
    if last["close"] > hi and (earlier.empty or (earlier["close"] <= hi).all()) and vol_ok:
        entry = float(last["close"])
        stop = float(lo)
        return Signal("intraday", symbol, "BUY", entry, stop,
                      entry + cfg["target_r"] * (entry - stop),
                      f"ORB high {hi:.2f} broken, vol x{last['volume']/avg_vol:.1f}")
    if cfg.get("allow_short") and last["close"] < lo and (earlier.empty or (earlier["close"] >= lo).all()) and vol_ok:
        entry = float(last["close"])
        stop = float(hi)
        return Signal("intraday", symbol, "SELL", entry, stop,
                      entry - cfg["target_r"] * (stop - entry),
                      f"ORB low {lo:.2f} broken, vol x{last['volume']/avg_vol:.1f}")
    return None


def atr(df, n=14):
    prev = df["close"].shift(1)
    tr = pd.concat([df["high"] - df["low"], (df["high"] - prev).abs(), (df["low"] - prev).abs()], axis=1).max(axis=1)
    return tr.rolling(n).mean()


def swing_signal(symbol, daily, cfg):
    """20-day breakout while above the 50-day average, with a volume surge.
    daily: daily candles where the LAST row is today's (near-close) candle."""
    n, dma = cfg["breakout_days"], cfg["trend_dma"]
    if daily is None or len(daily) < max(n, dma) + 15:
        return None
    last = daily.iloc[-1]
    prev = daily.iloc[:-1]
    prior_high = prev["high"].iloc[-n:].max()
    ma = daily["close"].rolling(dma).mean().iloc[-1]
    vol_avg = prev["volume"].iloc[-n:].mean()
    a = atr(daily).iloc[-1]
    if pd.isna(a) or pd.isna(ma):
        return None
    if last["close"] > prior_high and last["close"] > ma and vol_avg > 0 \
            and last["volume"] >= cfg["min_volume_ratio"] * vol_avg:
        entry = float(last["close"])
        stop = entry - cfg["atr_stop_mult"] * float(a)
        return Signal("swing", symbol, "BUY", entry, stop, entry + cfg["target_r"] * (entry - stop),
                      f"{n}-day high {prior_high:.2f} broken, above {dma}DMA")
    return None


def market_ok(index_daily, dma=50):
    """True when NIFTY 50 closed above its 50-day average (healthy market for breakouts)."""
    if index_daily is None or len(index_daily) < dma:
        return False
    c = index_daily["close"]
    return bool(c.iloc[-1] > c.rolling(dma).mean().iloc[-1])
