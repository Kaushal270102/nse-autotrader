"""The trading loop. Call tick(now) every ~15 seconds."""
import time as _time
from datetime import datetime, time, timedelta

import numpy as np

from . import risk
from .config import IST, hhmm
from .strategies import market_ok, orb_signal, swing_signal

OPEN, CLOSE = time(9, 15), time(15, 30)


class Engine:
    def __init__(self, cfg, db, data=None, broker=None):
        self.cfg, self.db = cfg, db
        self.data, self.broker = data, broker
        self.last_bucket = None
        self.notes = set()

    # ---------- helpers ----------
    def note_once(self, key, msg, level="info", now=None):
        if key not in self.notes:
            self.notes.add(key)
            self.db.log(msg, level, now)

    def is_trading_day(self, d):
        return d.weekday() < 5 and d.isoformat() not in set(self.cfg.get("holidays") or [])

    def held_days(self, entry_ts, today):
        start = datetime.fromisoformat(entry_ts).date()
        return int(np.busday_count(start, today, holidays=self.cfg.get("holidays") or []))

    def pnl(self, t, exit_px):
        sign = 1 if t["side"] == "BUY" else -1
        gross = (exit_px - t["entry"]) * t["qty"] * sign
        cost = self.cfg["costs_pct"][t["style"]] / 100 * t["entry"] * t["qty"]
        if t["style"] == "swing":
            cost += self.cfg.get("costs_flat_per_trade", 0)
        return round(gross - cost, 2)

    def close(self, t, px, reason, now):
        p = self.pnl(t, px)
        self.db.q("UPDATE trades SET exit=?, exit_ts=?, exit_reason=?, pnl=?, status='closed' WHERE id=?",
                  (px, now.isoformat(timespec="seconds"), reason, p, t["id"]))
        self.db.log(f"EXIT {t['style']} {t['symbol']} @ {px:.2f} ({reason}) P&L ₹{p:,.0f}", "trade", now)

    def day_pnl(self, day, prices):
        unreal = 0.0
        for t in self.db.open_trades():
            if t["status"] == "open" and t["symbol"] in prices:
                unreal += self.pnl(t, prices[t["symbol"]])
        return self.db.realized_pnl(day) + unreal

    # ---------- main ----------
    def tick(self, now=None):
        now = now or datetime.now(IST)
        day, t = now.date(), now.time()
        if not self.is_trading_day(day) or not (OPEN <= t <= CLOSE):
            return
        if self.data is None or self.broker is None:
            self.note_once(f"login-{day}", "Waiting for Zerodha login (open the dashboard and click Login).", "warn", now)
            return

        open_syms = [x["symbol"] for x in self.db.open_trades()]
        prices = self.data.ltp(open_syms) if open_syms else {}
        if self.db.get("flatten_now"):
            self.db.set("flatten_now", False)
            for tr in self.db.open_trades("intraday"):
                if tr["status"] == "open":
                    self.exit_trade(tr, prices.get(tr["symbol"], tr["entry"]), "manual exit", now)
        self.manage(now, prices)

        dp = self.day_pnl(day.isoformat(), prices)
        if dp <= -self.cfg["limits"]["max_daily_loss"]:
            self.note_once(f"loss-{day}", f"Daily loss limit reached (₹{dp:,.0f}). No new trades today.", "warn", now)
            if self.cfg["limits"]["square_off_on_daily_loss"]:
                for tr in self.db.open_trades("intraday"):
                    if tr["status"] == "open":
                        self.exit_trade(tr, prices.get(tr["symbol"], tr["entry"]), "daily loss limit", now)
            return

        if self.cfg["intraday"]["enabled"]:
            self.scan_intraday(now, dp)
        if self.cfg["swing"]["enabled"] and t >= hhmm(self.cfg["swing"]["scan_time"]):
            if self.db.get("swing_scan_day") != day.isoformat():
                self.db.set("swing_scan_day", day.isoformat())
                self.scan_swing(now, dp)

    def exit_trade(self, tr, ltp, reason, now):
        px = self.broker.exit(tr, ltp, reason)
        if px is None:
            self.db.log(f"{tr['symbol']}: exit order did not fill, will retry", "error", now)
            return
        self.close(tr, px, reason, now)

    def manage(self, now, prices):
        t = now.time()
        sq = hhmm(self.cfg["intraday"]["square_off"])
        swing_time = hhmm(self.cfg["swing"]["scan_time"])
        for tr in self.db.open_trades():
            ltp = prices.get(tr["symbol"])
            upd = self.broker.sync(tr, ltp)
            if upd:
                if upd.get("status") == "failed":
                    self.db.q("UPDATE trades SET status='failed' WHERE id=?", (tr["id"],))
                    continue
                if "closed" in upd:
                    self.close(tr, upd["closed"], upd["reason"], now)
                    continue
                if upd.get("status") == "open":
                    self.db.q("UPDATE trades SET status='open', entry=?, broker_ref=? WHERE id=?",
                              (upd["entry"], upd["broker_ref"], tr["id"]))
                    self.db.log(f"FILLED {tr['symbol']} @ {upd['entry']:.2f}; protective stop placed", "trade", now)
                    tr = {**tr, **upd}
            if tr["status"] != "open" or ltp is None:
                continue

            long = tr["side"] == "BUY"
            hit_target = ltp >= tr["target"] if long else ltp <= tr["target"]
            hit_stop = ltp <= tr["stop"] if long else ltp >= tr["stop"]
            # live: the exchange-side stop normally handles this; fallback if price gapped far past it
            gap_stop = (ltp <= tr["stop"] * 0.99) if long else (ltp >= tr["stop"] * 1.01)

            if tr["style"] == "intraday":
                if t >= sq:
                    self.exit_trade(tr, ltp, "square-off", now)
                elif hit_target:
                    self.exit_trade(tr, ltp, "target", now)
                elif hit_stop and (not self.broker.live or gap_stop):
                    self.exit_trade(tr, ltp, "stop", now)
            else:
                if not self.broker.live and (hit_target or hit_stop):
                    self.exit_trade(tr, ltp, "target" if hit_target else "stop", now)
                elif self.broker.live and gap_stop:
                    self.exit_trade(tr, ltp, "stop (fallback)", now)
                elif t >= swing_time and self.held_days(tr["entry_ts"], now.date()) >= self.cfg["swing"]["max_hold_days"]:
                    self.exit_trade(tr, ltp, "time exit", now)

    def try_enter(self, sig, now, dp):
        day = now.date().isoformat()
        c = self.cfg[sig.style]
        qty = risk.position_size(sig.entry, sig.stop, c["risk_per_trade"], self.cfg["capital"],
                                 self.cfg["limits"]["max_capital_per_trade_pct"])
        ok, why = risk.check(sig, qty, self.cfg, self.db, day, now.time(), dp)
        ts = now.isoformat(timespec="seconds")
        self.db.q("INSERT INTO signals(ts,style,symbol,side,entry,stop,target,qty,status,note) VALUES(?,?,?,?,?,?,?,?,?,?)",
                  (ts, sig.style, sig.symbol, sig.side, sig.entry, sig.stop, sig.target, qty,
                   "TAKEN" if ok else "BLOCKED", sig.note if ok else why))
        if not ok:
            self.db.log(f"SKIP {sig.symbol}: {why}", "info", now)
            return
        tr = {"style": sig.style, "symbol": sig.symbol, "side": sig.side, "qty": qty,
              "entry": sig.entry, "stop": sig.stop, "target": sig.target}
        status, fill, ref = self.broker.enter(tr, sig.entry)
        if status == "failed":
            return
        self.db.q("INSERT INTO trades(style,symbol,side,qty,entry,stop,target,entry_ts,status,broker_ref) VALUES(?,?,?,?,?,?,?,?,?,?)",
                  (sig.style, sig.symbol, sig.side, qty, fill or sig.entry, sig.stop, sig.target, ts, status, ref))
        self.db.log(f"ENTER {sig.style} {sig.side} {qty} {sig.symbol} @ {sig.entry:.2f} "
                    f"stop {sig.stop:.2f} target {sig.target:.2f} ({'live' if self.broker.live else 'paper'})", "trade", now)

    def scan_intraday(self, now, dp):
        c = self.cfg["intraday"]
        orb_end = (datetime.combine(now.date(), OPEN) + timedelta(minutes=c["orb_minutes"])).time()
        if not (orb_end <= now.time() <= hhmm(c["entry_until"])):
            return
        bucket = (now.hour * 60 + now.minute) // 5
        # run once per 5-min candle, a few seconds after it closes
        if bucket == self.last_bucket or now.second < 5:
            return
        self.last_bucket = bucket
        day = now.date().isoformat()
        seen = {r["symbol"] for r in self.db.rows("SELECT symbol FROM signals WHERE style='intraday' AND ts LIKE ?", (f"{day}%",))}
        candle_start = now.replace(second=0, microsecond=0) - timedelta(minutes=now.minute % 5)
        for sym in self.cfg["symbols"]:
            if sym in seen:
                continue
            try:
                bars = self.data.intraday(sym)
            except Exception as e:
                self.note_once(f"err-{sym}-{day}", f"{sym}: data error {e}", "warn", now)
                continue
            if bars is None:
                continue
            bars = bars[bars.index < candle_start]  # only closed candles
            if bars.empty or bars.index[-1].date() != now.date():
                continue
            sig = orb_signal(sym, bars, c)
            if sig:
                self.try_enter(sig, now, dp)

    def scan_swing(self, now, dp):
        self.db.log("Running swing scan", "info", now)
        if self.cfg["swing"].get("market_filter", True):
            idx = self.data.index_daily()
            if not market_ok(idx):
                self.db.log("NIFTY 50 is below its 50-day average: no new swing buys today", "info", now)
                return
        found = 0
        for sym in self.cfg["symbols"]:
            try:
                d = self.data.daily(sym)
            except Exception as e:
                self.db.log(f"{sym}: data error {e}", "warn", now)
                continue
            if d is None or d.index[-1].date() != now.date():
                continue
            sig = swing_signal(sym, d, self.cfg["swing"])
            if sig:
                found += 1
                self.try_enter(sig, now, dp)
        self.db.log(f"Swing scan done: {found} signal(s)", "info", now)

    def run_forever(self, ready_fn=None, every=15):
        self.db.log(f"Engine started in {self.cfg['mode'].upper()} mode")
        while True:
            try:
                if ready_fn:
                    ready_fn(self)
                self.tick()
            except Exception as e:
                self.db.log(f"engine error: {e!r}", "error")
            _time.sleep(every)
