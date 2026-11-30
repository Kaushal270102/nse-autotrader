"""Market data. Every provider returns pandas DataFrames with columns
open, high, low, close, volume and a tz-aware IST DatetimeIndex."""
import time as _time
from datetime import datetime, timedelta

import pandas as pd

from .config import IST


class KiteData:
    """Uses the paid Kite Connect plan (historical + live quotes)."""

    def __init__(self, kite):
        self.kite = kite
        self._inst = None

    def instruments(self):
        if self._inst is None:
            rows = self.kite.instruments("NSE")
            self._inst = {r["tradingsymbol"]: r for r in rows if r["segment"] == "NSE"}
        return self._inst

    def tick_size(self, symbol):
        return float(self.instruments().get(symbol, {}).get("tick_size") or 0.05)

    def candles(self, symbol, interval, days):
        inst = self.instruments().get(symbol)
        if not inst:
            return None
        to = datetime.now(IST)
        frm = to - timedelta(days=days)
        _time.sleep(0.35)  # historical API allows ~3 requests/second
        rows = self.kite.historical_data(inst["instrument_token"], frm, to, interval)
        if not rows:
            return None
        df = pd.DataFrame(rows).set_index("date")
        df.index = pd.to_datetime(df.index).tz_convert(IST)
        return df[["open", "high", "low", "close", "volume"]]

    def intraday(self, symbol, days=7):
        return self.candles(symbol, "5minute", days)

    def daily(self, symbol, days=400):
        return self.candles(symbol, "day", days)

    def index_daily(self, days=400):
        """NIFTY 50 index daily candles (used for the market-trend filter)."""
        to = datetime.now(IST)
        rows = self.kite.historical_data(256265, to - timedelta(days=days), to, "day")
        df = pd.DataFrame(rows).set_index("date")
        df.index = pd.to_datetime(df.index).tz_convert(IST)
        return df[["open", "high", "low", "close", "volume"]]

    def ltp(self, symbols):
        if not symbols:
            return {}
        out = self.kite.ltp([f"NSE:{s}" for s in symbols])
        return {k.split(":", 1)[1]: v["last_price"] for k, v in out.items()}


class YahooData:
    """Free, delayed data from Yahoo Finance. Fine for paper trading and backtests."""

    def __init__(self, suffix=".NS", index="^NSEI", tz=IST):
        import yfinance as yf
        self.yf, self.suffix, self.index, self.tz = yf, suffix, index, tz

    def tick_size(self, symbol):
        return 0.05

    def _get(self, symbol, interval, period, suffix=None):
        sfx = self.suffix if suffix is None else suffix
        df = self.yf.Ticker(symbol + sfx).history(period=period, interval=interval, auto_adjust=False)
        if df is None or df.empty:
            return None
        df = df.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]]
        df.index = df.index.tz_convert(self.tz) if df.index.tz else df.index.tz_localize(self.tz)
        return df

    def intraday(self, symbol, days=7):
        return self._get(symbol, "5m", f"{min(days, 59)}d")

    def daily(self, symbol, days=400):
        return self._get(symbol, "1d", f"{days}d")

    def index_daily(self, days=400):
        return self._get(self.index, "1d", f"{days}d", suffix="")

    def ltp(self, symbols):
        out = {}
        for s in symbols:
            df = self._get(s, "1m", "1d")
            if df is not None:
                out[s] = float(df["close"].iloc[-1])
        return out


def round_tick(price, tick=0.05):
    return round(round(price / tick) * tick, 2)
