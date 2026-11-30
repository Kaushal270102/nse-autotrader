"""Embed the paper bots' current open positions into live/index.html (run after the bots trade)."""
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bot.db import DB

ROOT = Path(__file__).resolve().parent.parent
pos, runs, booked = [], [], {}
for f, name in [("paper/trader.db", "2:45 PM bot"), ("paper/allday.db", "All-day bot")]:
    db = DB(ROOT / f)
    for t in db.open_trades("swing"):
        pos.append({"bot": name, "sym": t["symbol"], "qty": t["qty"], "entry": round(t["entry"], 2),
                    "stop": round(t["stop"], 2), "target": round(t["target"], 2), "since": t["entry_ts"][:16]})
    booked[name] = round(db.realized_pnl(""), 2)
    runs.append(f"{name.split(' bot')[0]} {db.get('last_run', '–')}")
p = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "live" / "index.html")
s = p.read_text()
P = "/*POS*/" + json.dumps(pos).replace("<", "\\u003c") + "/*END*/"
I = "/*INFO*/" + json.dumps({"runs": " · ".join(runs), "booked": booked}).replace("<", "\\u003c") + "/*END*/"
s = re.sub(r"/\*POS\*/.*?/\*END\*/", lambda m: P, s, flags=re.S)
s = re.sub(r"/\*INFO\*/.*?/\*END\*/", lambda m: I, s, flags=re.S)
p.write_text(s)
print(len(pos), "positions embedded;", " · ".join(runs))
