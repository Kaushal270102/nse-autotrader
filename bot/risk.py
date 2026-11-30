"""Position sizing and the safety checks every order must pass."""
import math


def position_size(entry, stop, risk_amount, capital, max_pct, fractional=False):
    risk_per_share = abs(entry - stop)
    if risk_per_share <= 0 or entry <= 0:
        return 0
    by_risk = risk_amount / risk_per_share
    by_capital = capital * max_pct / 100 / entry
    q = min(by_risk, by_capital)
    if fractional:  # e.g. US brokers sell fractions of a share
        q = math.floor(q * 10000) / 10000
        return q if q * entry >= 1 else 0
    return max(0, math.floor(q))


def check(sig, qty, cfg, db, day, now_t, day_pnl):
    """Return (ok, reason). Blocks the trade if any rule fails."""
    from .config import hhmm
    if db.get("kill_switch", False):
        return False, "kill switch is ON"
    if day_pnl <= -cfg["limits"]["max_daily_loss"]:
        return False, f"daily loss limit hit ({day_pnl:.0f})"
    if qty <= 0:
        return False, "quantity is 0 (stop too wide for risk/capital)"
    if any(t["symbol"] == sig.symbol for t in db.open_trades()):
        return False, "already holding this stock"
    if sig.style == "intraday":
        c = cfg["intraday"]
        if now_t > hhmm(c["entry_until"]):
            return False, "past intraday entry window"
        if db.trades_entered(day, "intraday") >= c["max_trades_per_day"]:
            return False, "max intraday trades for today reached"
    else:
        if len(db.open_trades("swing")) >= cfg["swing"]["max_open_positions"]:
            return False, "max swing positions open"
    used = sum(t["entry"] * t["qty"] for t in db.open_trades())
    if used + sig.entry * qty > cfg["capital"]:
        return False, "not enough free capital"
    return True, "PASS"
