"""Offline tests with synthetic market data.  Run:  python -m pytest -q"""
import sys
from datetime import datetime, timedelta, time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bot import config, risk  # noqa: E402
from bot.broker import PaperBroker  # noqa: E402
from bot.db import DB  # noqa: E402
from bot.engine import Engine  # noqa: E402
from bot.strategies import orb_signal, swing_signal  # noqa: E402

IST = config.IST
DAY = datetime(2026, 12, 1, tzinfo=IST).date()  # a Tuesday


def day_bars(d, base, breakout_at=None, jump=0.0, vol=1000, drift=0.0):
    idx = pd.date_range(datetime.combine(d, time(9, 15), IST), periods=75, freq="5min")
    rows, px = [], base
    for i, ts in enumerate(idx):
        o = px
        c = o * (1 + drift)
        v = vol
        if i < 3:  # opening range: +-0.5%
            hi, lo, c = base * 1.005, base * 0.995, base
        else:
            if breakout_at is not None and ts.time() == breakout_at:
                c = base * (1 + jump)
                v = vol * 3
            elif breakout_at is not None and ts.time() > breakout_at:
                c = px * 1.001
            else:
                c = base * (1 + 0.002 * np.sin(i))
            hi, lo = max(o, c) * 1.0005, min(o, c) * 0.9995
        rows.append((o, hi, lo, c, v))
        px = c
    return pd.DataFrame(rows, index=idx, columns=["open", "high", "low", "close", "volume"])


def multi_day(breakout_at=time(10, 0), jump=0.008):
    prior = [day_bars(DAY - timedelta(days=k), 100) for k in (5, 4, 3, 2, 1)]
    return pd.concat(prior + [day_bars(DAY, 100, breakout_at, jump)])


def cfg():
    c = config.load()
    c["mode"] = "paper"
    c["symbols"] = ["AAA", "BBB"]
    c["holidays"] = []
    c["intraday"]["enabled"] = True
    return c


# ---------------- strategy tests ----------------
def test_orb_fires_on_breakout():
    c = cfg()["intraday"]
    bars = multi_day()
    upto = bars[bars.index <= datetime.combine(DAY, time(10, 0), IST)]
    s = orb_signal("AAA", upto, c)
    assert s and s.side == "BUY"
    assert s.stop < s.entry < s.target
    assert abs((s.target - s.entry) - 2 * (s.entry - s.stop)) < 1e-6


def test_orb_no_signal_before_breakout_or_twice():
    c = cfg()["intraday"]
    bars = multi_day()
    before = bars[bars.index <= datetime.combine(DAY, time(9, 55), IST)]
    assert orb_signal("AAA", before, c) is None
    later = bars[bars.index <= datetime.combine(DAY, time(10, 10), IST)]
    assert orb_signal("AAA", later, c) is None  # only the FIRST close above fires


def test_swing_breakout():
    n = 120
    idx = pd.date_range("2026-06-01", periods=n, freq="B", tz=IST)
    close = np.linspace(100, 130, n)
    close[-1] = close[-2] * 1.05
    df = pd.DataFrame({"open": close * 0.995, "high": close * 1.005, "low": close * 0.99,
                       "close": close, "volume": 1000.0}, index=idx)
    df.iloc[-1, df.columns.get_loc("volume")] = 3000
    s = swing_signal("AAA", df, cfg()["swing"])
    assert s and s.stop < s.entry < s.target
    df.iloc[-1, df.columns.get_loc("volume")] = 1000
    assert swing_signal("AAA", df, cfg()["swing"]) is None  # no volume surge -> no trade


def test_position_size():
    assert risk.position_size(100, 98, 500, 100000, 25) == 250
    assert risk.position_size(1000, 999, 500, 100000, 25) == 25   # capped by 25% capital
    assert risk.position_size(100, 100, 500, 100000, 25) == 0


# ---------------- full simulated day ----------------
class FakeData:
    def __init__(self, bars):
        self.bars = bars
        self.now = None

    def tick_size(self, s):
        return 0.05

    def intraday(self, sym, days=7):
        return self.bars[sym][self.bars[sym].index <= self.now] if sym in self.bars else None

    def daily(self, sym, days=400):
        return None

    def ltp(self, syms):
        out = {}
        for s in syms:
            b = self.bars[s][self.bars[s].index <= self.now]
            out[s] = float(b["close"].iloc[-1])
        return out


def run_day(tmp_path, bars, c):
    db = DB(tmp_path / "t.db")
    data = FakeData(bars)
    eng = Engine(c, db, data, PaperBroker())
    t = datetime.combine(DAY, time(9, 15), IST)
    while t.time() <= time(15, 30):
        data.now = t
        eng.tick(t)
        t += timedelta(seconds=15)
    return db


def test_full_day_target_hit(tmp_path):
    c = cfg()
    c["swing"]["enabled"] = False
    db = run_day(tmp_path, {"AAA": multi_day(), "BBB": pd.concat([day_bars(DAY - timedelta(days=k), 50) for k in (5, 4, 3, 2, 1)] + [day_bars(DAY, 50)])}, c)
    trades = db.rows("SELECT * FROM trades")
    assert len(trades) == 1 and trades[0]["symbol"] == "AAA"
    t = trades[0]
    assert t["status"] == "closed" and t["exit_reason"] in ("target", "square-off")
    assert db.open_trades() == []
    print(t)


def test_square_off_and_kill_switch(tmp_path):
    c = cfg()
    c["swing"]["enabled"] = False
    c["intraday"]["target_r"] = 50  # unreachable -> must be squared off at 15:10
    db = run_day(tmp_path, {"AAA": multi_day()}, c | {"symbols": ["AAA"]})
    t = db.rows("SELECT * FROM trades")[0]
    assert t["exit_reason"] == "square-off" and t["exit_ts"].startswith(f"{DAY}T15:10")

    db2 = DB(tmp_path / "k.db")
    db2.set("kill_switch", True)
    data = FakeData({"AAA": multi_day()})
    eng = Engine(c | {"symbols": ["AAA"]}, db2, data, PaperBroker())
    for m in range(0, 120):
        now = datetime.combine(DAY, time(9, 15), IST) + timedelta(minutes=m, seconds=10)
        data.now = now
        eng.tick(now)
    assert db2.rows("SELECT * FROM trades") == []
    assert db2.rows("SELECT status FROM signals")[0]["status"] == "BLOCKED"


def test_daily_loss_limit_blocks(tmp_path):
    c = cfg() | {"symbols": ["AAA"]}
    db = DB(tmp_path / "l.db")
    db.q("INSERT INTO trades(style,symbol,side,qty,entry,stop,target,entry_ts,exit,exit_ts,exit_reason,pnl,status) "
         "VALUES('intraday','ZZZ','BUY',1,1,1,1,?,1,?, 'stop', -2000, 'closed')",
         (f"{DAY}T09:20:00", f"{DAY}T09:25:00"))
    data = FakeData({"AAA": multi_day()})
    eng = Engine(c, db, data, PaperBroker())
    for m in range(0, 120):
        now = datetime.combine(DAY, time(9, 15), IST) + timedelta(minutes=m, seconds=10)
        data.now = now
        eng.tick(now)
    assert len(db.rows("SELECT * FROM trades")) == 1  # only the seeded losing trade


# ---------------- live broker against a mock Kite ----------------
class MockKite:
    from kiteconnect import KiteConnect as _K
    VARIETY_REGULAR, EXCHANGE_NSE, VALIDITY_DAY = _K.VARIETY_REGULAR, _K.EXCHANGE_NSE, _K.VALIDITY_DAY
    PRODUCT_MIS, PRODUCT_CNC, GTT_TYPE_OCO = _K.PRODUCT_MIS, _K.PRODUCT_CNC, _K.GTT_TYPE_OCO

    def __init__(self):
        self.orders_ = {}
        self.calls = []
        self.gtts = {}

    def place_order(self, **kw):
        oid = str(len(self.orders_) + 1)
        st = "TRIGGER PENDING" if kw["order_type"] == "SL" else "COMPLETE"
        self.orders_[oid] = {**kw, "status": st, "average_price": kw["price"], "order_id": oid}
        self.calls.append(("place", kw["transaction_type"], kw["product"], kw["order_type"], kw["price"], kw.get("trigger_price")))
        return oid

    def order_history(self, oid):
        return [self.orders_[oid]]

    def modify_order(self, *a, **k):
        pass

    def cancel_order(self, variety, oid):
        self.orders_[oid]["status"] = "CANCELLED"
        self.calls.append(("cancel", oid))

    def place_gtt(self, **kw):
        self.gtts["g1"] = {"status": "active", **kw}
        self.calls.append(("gtt", kw["trigger_values"]))
        return {"trigger_id": "g1"}

    def get_gtt(self, gid):
        return self.gtts[gid]

    def delete_gtt(self, gid):
        self.calls.append(("delete_gtt", gid))

    def orders(self):
        return list(self.orders_.values())


def test_kite_broker_flows(tmp_path, monkeypatch):
    import bot.broker as br
    monkeypatch.setattr(br._time, "sleep", lambda s: None)
    db = DB(tmp_path / "b.db")
    k = MockKite()
    data = FakeData({"AAA": multi_day()})
    data.now = datetime.combine(DAY, time(11, 0), IST)
    b = br.KiteBroker(k, data, db)

    # intraday: entry -> fill -> SL placed -> target exit cancels SL
    t = {"style": "intraday", "symbol": "AAA", "side": "BUY", "qty": 10, "entry": 100.8, "stop": 99.5,
         "target": 103.4, "status": "pending", "broker_ref": None}
    st, fill, ref = b.enter(t, 100.8)
    assert st == "pending"
    t["broker_ref"] = ref
    upd = b.sync(t, 100.9)
    assert upd["status"] == "open" and "sl" in upd["broker_ref"]
    t.update(upd)
    assert b.sync(t, 101) is None  # SL still pending
    px = b.exit(t, 103.5, "target")
    assert px is not None
    kinds = [c[0] for c in k.calls]
    assert kinds == ["place", "place", "cancel", "place"]
    assert k.calls[1][3] == "SL" and k.calls[1][5] == 99.5

    # swing: entry -> fill -> GTT OCO with [stop, target]
    s = {"style": "swing", "symbol": "AAA", "side": "BUY", "qty": 5, "entry": 120, "stop": 114,
         "target": 138, "status": "pending", "broker_ref": None}
    st, _, ref = b.enter(s, 120)
    s["broker_ref"] = ref
    upd = b.sync(s, 120)
    assert upd["status"] == "open" and k.calls[-1] == ("gtt", [114.0, 138.0])
    print(k.calls)


def test_fractional_sizing():
    assert risk.position_size(150, 145, 2.5, 250, 32.5, fractional=True) == 0.5
    assert risk.position_size(400, 380, 2.5, 250, 32.5, fractional=True) == 0.125
    assert risk.position_size(150, 145, 2.5, 250, 32.5) == 0  # whole shares only -> too small
