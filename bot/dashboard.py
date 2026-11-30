"""Web dashboard: status, P&L, positions, signals, trade log, Zerodha login and kill switch."""
from datetime import datetime
from functools import wraps

from flask import Flask, Response, redirect, render_template_string, request

from .config import IST

PAGE = """<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="refresh" content="30">
<title>NSE AutoTrader</title><style>
:root{--bg:#0f1115;--card:#171a21;--line:#262a33;--txt:#e6e8eb;--mut:#8b919c;--g:#22c55e;--r:#ef4444;--a:#f59e0b}
*{box-sizing:border-box}body{margin:0;font:14px/1.45 -apple-system,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--txt)}
.wrap{max-width:1100px;margin:auto;padding:16px}
header{display:flex;flex-wrap:wrap;gap:10px;align-items:center;justify-content:space-between;margin-bottom:14px}
h1{font-size:18px;margin:0}h2{font-size:13px;text-transform:uppercase;letter-spacing:.06em;color:var(--mut);margin:22px 0 8px}
.badge{padding:3px 9px;border-radius:99px;font-size:12px;font-weight:600}
.paper{background:#1e3a5f;color:#93c5fd}.live{background:#5f1e1e;color:#fca5a5}
.ok{color:var(--g)}.bad{color:var(--r)}.warn{color:var(--a)}
.btns{display:flex;gap:8px;flex-wrap:wrap}
button,.btn{background:var(--card);border:1px solid var(--line);color:var(--txt);padding:7px 12px;border-radius:8px;font-size:13px;cursor:pointer;text-decoration:none}
.danger{border-color:#7f1d1d;color:#fca5a5}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}
.stat{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px}
.stat b{display:block;font-size:20px;margin-top:2px}.stat span{color:var(--mut);font-size:12px}
.tbl{overflow-x:auto;background:var(--card);border:1px solid var(--line);border-radius:10px}
table{width:100%;border-collapse:collapse;font-size:13px}th,td{padding:8px 10px;text-align:left;border-bottom:1px solid var(--line);white-space:nowrap}
th{color:var(--mut);font-weight:500}tr:last-child td{border:0}.empty{padding:12px;color:var(--mut)}
.log{font:12px ui-monospace,Menlo,monospace;max-height:280px;overflow:auto;padding:10px}
.log div{padding:2px 0}.lv-trade{color:#93c5fd}.lv-error{color:var(--r)}.lv-warn{color:var(--a)}
</style></head><body><div class="wrap">
<header>
 <div><h1>NSE AutoTrader <span class="badge {{mode}}">{{mode|upper}}</span></h1>
 <div style="color:var(--mut);font-size:12px">{{now}} IST · Zerodha:
  {% if logged %}<span class="ok">connected</span>{% elif needs_login %}<span class="bad">not logged in today</span>{% else %}<span class="mut">not needed (Yahoo paper data)</span>{% endif %}
  · Trading: {% if kill %}<span class="bad">PAUSED</span>{% else %}<span class="ok">active</span>{% endif %}</div></div>
 <div class="btns">
  {% if needs_login and not logged %}<a class="btn" href="/login">Login to Zerodha</a>{% endif %}
  <form method="post" action="/kill"><button>{{ 'Resume trading' if kill else 'Pause new trades' }}</button></form>
  <form method="post" action="/flatten" onsubmit="return confirm('Exit all intraday positions now?')"><button class="danger">Exit all intraday</button></form>
 </div>
</header>

<div class="stats">
 <div class="stat"><span>Today's P&L (closed)</span><b class="{{'ok' if today_pnl>=0 else 'bad'}}">₹{{'{:,.0f}'.format(today_pnl)}}</b></div>
 <div class="stat"><span>Daily loss limit</span><b>₹{{'{:,.0f}'.format(max_loss)}}</b></div>
 <div class="stat"><span>Intraday trades today</span><b>{{intra_count}} / {{intra_max}}</b></div>
 <div class="stat"><span>Open positions</span><b>{{open|length}}</b></div>
 <div class="stat"><span>All-time P&L</span><b class="{{'ok' if total_pnl>=0 else 'bad'}}">₹{{'{:,.0f}'.format(total_pnl)}}</b></div>
 <div class="stat"><span>Win rate ({{n_closed}} trades)</span><b>{{win_rate}}</b></div>
</div>

<h2>Open positions</h2><div class="tbl">{% if open %}<table><tr><th>Stock</th><th>Style</th><th>Side</th><th>Qty</th><th>Entry</th><th>Stop</th><th>Target</th><th>Status</th><th>Since</th></tr>
{% for t in open %}<tr><td><b>{{t.symbol}}</b></td><td>{{t.style}}</td><td>{{t.side}}</td><td>{{t.qty}}</td><td>{{'%.2f'%t.entry}}</td><td>{{'%.2f'%t.stop}}</td><td>{{'%.2f'%t.target}}</td><td>{{t.status}}</td><td>{{t.entry_ts[5:16].replace('T',' ')}}</td></tr>{% endfor %}
</table>{% else %}<div class="empty">No open positions.</div>{% endif %}</div>

<h2>Today's signals</h2><div class="tbl">{% if signals %}<table><tr><th>Time</th><th>Stock</th><th>Style</th><th>Entry</th><th>Stop</th><th>Target</th><th>Qty</th><th>Result</th><th>Why</th></tr>
{% for s in signals %}<tr><td>{{s.ts[11:16]}}</td><td><b>{{s.symbol}}</b> {{s.side}}</td><td>{{s.style}}</td><td>{{'%.2f'%s.entry}}</td><td>{{'%.2f'%s.stop}}</td><td>{{'%.2f'%s.target}}</td><td>{{s.qty}}</td>
<td class="{{'ok' if s.status=='TAKEN' else 'warn'}}">{{s.status}}</td><td style="color:var(--mut)">{{s.note}}</td></tr>{% endfor %}
</table>{% else %}<div class="empty">No signals yet today.</div>{% endif %}</div>

<h2>Closed trades</h2><div class="tbl">{% if closed %}<table><tr><th>Exit</th><th>Stock</th><th>Style</th><th>Qty</th><th>Entry</th><th>Exit</th><th>Reason</th><th>P&L</th></tr>
{% for t in closed %}<tr><td>{{t.exit_ts[5:16].replace('T',' ')}}</td><td><b>{{t.symbol}}</b></td><td>{{t.style}}</td><td>{{t.qty}}</td><td>{{'%.2f'%t.entry}}</td><td>{{'%.2f'%t.exit}}</td><td>{{t.exit_reason}}</td>
<td class="{{'ok' if t.pnl>=0 else 'bad'}}">₹{{'{:,.0f}'.format(t.pnl)}}</td></tr>{% endfor %}
</table>{% else %}<div class="empty">No closed trades yet.</div>{% endif %}</div>

<h2>Activity</h2><div class="tbl log">{% for e in events %}<div class="lv-{{e.level}}">{{e.ts[5:]}} {{e.msg}}</div>{% else %}<div class="empty">Nothing yet.</div>{% endfor %}</div>
<p style="color:var(--mut);font-size:12px;margin-top:18px">P&L includes estimated charges. Always cross-check with Zerodha Console. Not investment advice.</p>
</div></body></html>"""


def create_app(cfg, db, kite_factory=None):
    app = Flask(__name__)

    def auth(f):
        @wraps(f)
        def w(*a, **k):
            a_ = request.authorization
            if not a_ or a_.username != cfg["dash_user"] or a_.password != cfg["dash_password"]:
                return Response("Login required", 401, {"WWW-Authenticate": 'Basic realm="AutoTrader"'})
            return f(*a, **k)
        return w

    @app.route("/")
    @auth
    def home():
        now = datetime.now(IST)
        day = now.date().isoformat()
        closed = db.rows("SELECT * FROM trades WHERE status='closed' ORDER BY exit_ts DESC LIMIT 30")
        allc = db.rows("SELECT pnl FROM trades WHERE status='closed'")
        wins = sum(1 for r in allc if r["pnl"] > 0)
        tok = db.get("kite_token") or {}
        needs_login = cfg["mode"] == "live" or cfg["data_source"] == "kite"
        return render_template_string(
            PAGE, mode=cfg["mode"], now=now.strftime("%d %b %Y %H:%M"),
            logged=tok.get("date") == day, needs_login=needs_login, kill=db.get("kill_switch", False),
            today_pnl=db.realized_pnl(day), max_loss=cfg["limits"]["max_daily_loss"],
            intra_count=db.trades_entered(day, "intraday"), intra_max=cfg["intraday"]["max_trades_per_day"],
            open=db.open_trades(), total_pnl=sum(r["pnl"] for r in allc), n_closed=len(allc),
            win_rate=f"{wins/len(allc)*100:.0f}%" if allc else "–",
            signals=db.rows("SELECT * FROM signals WHERE ts LIKE ? ORDER BY ts DESC", (f"{day}%",)),
            closed=closed, events=db.rows("SELECT * FROM events ORDER BY id DESC LIMIT 60"))

    @app.route("/login")
    @auth
    def login():
        if not cfg["kite_api_key"]:
            return "Set KITE_API_KEY and KITE_API_SECRET in .env first.", 400
        return redirect(f"https://kite.zerodha.com/connect/login?v=3&api_key={cfg['kite_api_key']}")

    @app.route("/kite/callback")
    @auth
    def callback():
        rt = request.args.get("request_token")
        if not rt:
            return "Missing request_token", 400
        from kiteconnect import KiteConnect
        k = KiteConnect(api_key=cfg["kite_api_key"])
        sess = k.generate_session(rt, api_secret=cfg["kite_api_secret"])
        db.set("kite_token", {"token": sess["access_token"], "date": datetime.now(IST).date().isoformat()})
        db.log(f"Zerodha login OK ({sess.get('user_id','')})")
        return redirect("/")

    @app.route("/kill", methods=["POST"])
    @auth
    def kill():
        v = not db.get("kill_switch", False)
        db.set("kill_switch", v)
        db.log("Trading PAUSED by user" if v else "Trading RESUMED by user", "warn")
        return redirect("/")

    @app.route("/flatten", methods=["POST"])
    @auth
    def flatten():
        db.set("flatten_now", True)
        db.log("User requested exit of all intraday positions", "warn")
        return redirect("/")

    return app
