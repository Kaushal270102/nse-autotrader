"""Order execution. PaperBroker simulates fills; KiteBroker sends real orders to Zerodha.

Both expose:
  enter(trade, ltp)        -> (status, fill_price, ref)   status: open | pending | failed
  sync(trade, ltp)         -> None or dict of updates (fill, stop-out, etc.)
  exit(trade, ltp, reason) -> exit_price or None
"""
import json
import time as _time
from datetime import datetime

from .config import IST
from .data import round_tick

TAG = "autotrd"


class PaperBroker:
    live = False

    def enter(self, trade, ltp):
        return "open", ltp, ""

    def sync(self, trade, ltp):
        # Paper stops/targets are checked by the engine against the live price.
        return None

    def exit(self, trade, ltp, reason):
        return ltp


class KiteBroker:
    live = True

    def __init__(self, kite, data, db):
        self.k = kite
        self.data = data
        self.db = db

    # ---------- helpers ----------
    def _tick(self, sym):
        return self.data.tick_size(sym)

    def _history(self, order_id):
        h = self.k.order_history(order_id)
        return h[-1] if h else {}

    def _marketable(self, sym, side, ltp, buffer):
        p = ltp * (1 + buffer) if side == "BUY" else ltp * (1 - buffer)
        return round_tick(p, self._tick(sym))

    def _place(self, sym, side, qty, product, order_type="LIMIT", price=None, trigger=None):
        return self.k.place_order(
            variety=self.k.VARIETY_REGULAR, exchange=self.k.EXCHANGE_NSE, tradingsymbol=sym,
            transaction_type=side, quantity=qty, product=product, order_type=order_type,
            price=price, trigger_price=trigger, validity=self.k.VALIDITY_DAY, tag=TAG)

    def _fill_now(self, sym, side, qty, product, ltp):
        """Marketable limit order, re-priced up to 3 times. Returns avg fill price or None."""
        oid = self._place(sym, side, qty, product, price=self._marketable(sym, side, ltp, 0.002))
        for attempt in range(3):
            _time.sleep(3)
            st = self._history(oid)
            if st.get("status") == "COMPLETE":
                return float(st["average_price"])
            if st.get("status") in ("REJECTED", "CANCELLED"):
                self.db.log(f"{sym} {side} order {st.get('status')}: {st.get('status_message')}", "error")
                return None
            new_ltp = self.data.ltp([sym]).get(sym, ltp)
            self.k.modify_order(self.k.VARIETY_REGULAR, oid, order_type="LIMIT",
                                price=self._marketable(sym, side, new_ltp, 0.004 * (attempt + 2)))
        self.db.log(f"{sym} {side} not filled after retries; check Kite manually (order {oid})", "error")
        return None

    def _product(self, trade):
        return self.k.PRODUCT_MIS if trade["style"] == "intraday" else self.k.PRODUCT_CNC

    @staticmethod
    def _opp(side):
        return "SELL" if side == "BUY" else "BUY"

    # ---------- interface ----------
    def enter(self, trade, ltp):
        sym, side, qty = trade["symbol"], trade["side"], trade["qty"]
        price = self._marketable(sym, side, ltp, 0.002)
        oid = self._place(sym, side, qty, self._product(trade), price=price)
        return "pending", None, json.dumps({"entry": oid, "placed": datetime.now(IST).isoformat()})

    def _protect(self, trade, fill):
        """After entry fills: exchange-side stop for intraday, GTT OCO (stop+target) for swing."""
        sym, qty, opp = trade["symbol"], trade["qty"], self._opp(trade["side"])
        tick = self._tick(sym)
        if trade["style"] == "intraday":
            trig = round_tick(trade["stop"], tick)
            limit = round_tick(trig * (0.99 if opp == "SELL" else 1.01), tick)
            return {"sl": self._place(sym, opp, qty, self.k.PRODUCT_MIS, "SL", limit, trig)}
        gid = self.k.place_gtt(
            trigger_type=self.k.GTT_TYPE_OCO, tradingsymbol=sym, exchange=self.k.EXCHANGE_NSE,
            trigger_values=[round_tick(trade["stop"], tick), round_tick(trade["target"], tick)],
            last_price=fill,
            orders=[
                {"transaction_type": "SELL", "quantity": qty, "order_type": "LIMIT",
                 "product": "CNC", "price": round_tick(trade["stop"] * 0.99, tick)},
                {"transaction_type": "SELL", "quantity": qty, "order_type": "LIMIT",
                 "product": "CNC", "price": round_tick(trade["target"], tick)},
            ])
        return {"gtt": gid["trigger_id"] if isinstance(gid, dict) else gid}

    def sync(self, trade, ltp):
        ref = json.loads(trade["broker_ref"] or "{}")
        if trade["status"] == "pending":
            st = self._history(ref["entry"])
            s = st.get("status")
            if s == "COMPLETE":
                fill = float(st["average_price"])
                ref.update(self._protect(trade, fill))
                return {"status": "open", "entry": fill, "broker_ref": json.dumps(ref)}
            if s in ("REJECTED", "CANCELLED"):
                self.db.log(f"{trade['symbol']} entry {s}: {st.get('status_message')}", "error")
                return {"status": "failed"}
            placed = datetime.fromisoformat(ref["placed"])
            if (datetime.now(IST) - placed).total_seconds() > 120:
                self.k.cancel_order(self.k.VARIETY_REGULAR, ref["entry"])
                self.db.log(f"{trade['symbol']} entry not filled in 2 min, cancelled", "warn")
                return {"status": "failed"}
            return None

        # open trade: did the protective order execute?
        if "sl" in ref:
            st = self._history(ref["sl"])
            if st.get("status") == "COMPLETE":
                return {"closed": float(st["average_price"]), "reason": "stop"}
        if "gtt" in ref:
            g = self.k.get_gtt(ref["gtt"])
            if g.get("status") == "triggered":
                for o in self.k.orders():
                    if o["tradingsymbol"] == trade["symbol"] and o["transaction_type"] == "SELL" \
                            and o["product"] == "CNC" and o["status"] == "COMPLETE":
                        px = float(o["average_price"])
                        return {"closed": px, "reason": "target" if px >= trade["entry"] else "stop"}
        return None

    def exit(self, trade, ltp, reason):
        ref = json.loads(trade["broker_ref"] or "{}")
        try:
            if "sl" in ref:
                self.k.cancel_order(self.k.VARIETY_REGULAR, ref["sl"])
            if "gtt" in ref:
                self.k.delete_gtt(ref["gtt"])
        except Exception as e:  # already executed/cancelled
            self.db.log(f"{trade['symbol']}: could not cancel protective order ({e})", "warn")
            hit = self.sync(trade, ltp)
            if hit and "closed" in hit:
                return hit["closed"]
        return self._fill_now(trade["symbol"], self._opp(trade["side"]), trade["qty"],
                              self._product(trade), ltp)
