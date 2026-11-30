"""Start the bot: trading engine (background thread) + dashboard.
    python run.py
"""
import threading
from datetime import datetime

from bot import config
from bot.broker import KiteBroker, PaperBroker
from bot.dashboard import create_app
from bot.data import KiteData, YahooData
from bot.db import DB
from bot.engine import Engine

cfg = config.load()
db = DB()
engine = Engine(cfg, db)
_current = {"token": None}


def ensure_session(eng):
    """Wire data + broker. Kite needs a fresh login every trading day."""
    if cfg["data_source"] == "yahoo" and cfg["mode"] == "paper":
        if eng.data is None:
            eng.data, eng.broker = YahooData(), PaperBroker()
        return
    tok = db.get("kite_token") or {}
    today = datetime.now(config.IST).date().isoformat()
    if tok.get("date") != today:
        eng.data = eng.broker = None
        return
    if tok["token"] != _current["token"]:
        from kiteconnect import KiteConnect
        k = KiteConnect(api_key=cfg["kite_api_key"])
        k.set_access_token(tok["token"])
        eng.data = KiteData(k)
        eng.broker = KiteBroker(k, eng.data, db) if cfg["mode"] == "live" else PaperBroker()
        _current["token"] = tok["token"]
        db.log(f"Session ready: data=kite, orders={'LIVE Zerodha' if cfg['mode']=='live' else 'paper'}")


if __name__ == "__main__":
    if cfg["mode"] == "live":
        print("\n*** LIVE MODE: the bot will place REAL orders on your Zerodha account. ***\n")
    threading.Thread(target=engine.run_forever, kwargs={"ready_fn": ensure_session}, daemon=True).start()
    create_app(cfg, db).run(host=cfg["dashboard"]["host"], port=cfg["dashboard"]["port"])
