"""SQLite storage: signals, trades, events log and small key/value state."""
import json
import sqlite3
import threading
from datetime import datetime

from .config import IST, ROOT

SCHEMA = """
CREATE TABLE IF NOT EXISTS signals (id INTEGER PRIMARY KEY, ts TEXT, style TEXT, symbol TEXT,
  side TEXT, entry REAL, stop REAL, target REAL, qty INTEGER, status TEXT, note TEXT);
CREATE TABLE IF NOT EXISTS trades (id INTEGER PRIMARY KEY, style TEXT, symbol TEXT, side TEXT,
  qty INTEGER, entry REAL, stop REAL, target REAL, entry_ts TEXT, exit REAL, exit_ts TEXT,
  exit_reason TEXT, pnl REAL, status TEXT, broker_ref TEXT);
CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, ts TEXT, level TEXT, msg TEXT);
CREATE TABLE IF NOT EXISTS state (k TEXT PRIMARY KEY, v TEXT);
"""


class DB:
    def __init__(self, path=None):
        self.conn = sqlite3.connect(path or ROOT / "trader.db", check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.lock = threading.Lock()
        self.conn.executescript(SCHEMA)

    def q(self, sql, args=()):
        with self.lock:
            cur = self.conn.execute(sql, args)
            self.conn.commit()
            return cur

    def rows(self, sql, args=()):
        return [dict(r) for r in self.q(sql, args).fetchall()]

    # --- state ---
    def get(self, k, default=None):
        r = self.q("SELECT v FROM state WHERE k=?", (k,)).fetchone()
        return json.loads(r["v"]) if r else default

    def set(self, k, v):
        self.q("INSERT OR REPLACE INTO state(k,v) VALUES(?,?)", (k, json.dumps(v)))

    # --- log ---
    def log(self, msg, level="info", now=None):
        ts = (now or datetime.now(IST)).strftime("%Y-%m-%d %H:%M:%S")
        print(f"[{ts}] {level.upper()}: {msg}", flush=True)
        self.q("INSERT INTO events(ts,level,msg) VALUES(?,?,?)", (ts, level, msg))

    # --- trades ---
    def open_trades(self, style=None):
        sql = "SELECT * FROM trades WHERE status IN ('pending','open')"
        args = ()
        if style:
            sql += " AND style=?"
            args = (style,)
        return self.rows(sql, args)

    def realized_pnl(self, day):
        r = self.q("SELECT COALESCE(SUM(pnl),0) s FROM trades WHERE status='closed' AND exit_ts LIKE ?",
                   (f"{day}%",)).fetchone()
        return r["s"]

    def trades_entered(self, day, style):
        r = self.q("SELECT COUNT(*) c FROM trades WHERE style=? AND entry_ts LIKE ?",
                   (style, f"{day}%")).fetchone()
        return r["c"]
