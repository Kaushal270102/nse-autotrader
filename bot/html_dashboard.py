"""Builds the self-contained HTML dashboard (docs/index.html)."""
import json

TEMPLATE = r"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>NSE AutoTrader</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;600;700;800&display=swap" rel="stylesheet">
<style>
/* VOICE: a trading desk's daily report: plain, exact, numbers first.
   IDEA: the end-of-day P&L sheet a broker hands you.
   PICTURE: the equity curve, full width at the top, with the P&L figure on a yellow slab.
   COLOUR and TYPE: white / ink #101418, one warm-yellow slab, slate; green/red only for gains/losses. Manrope.
   LAYOUT: figure first: curve + key figure, then KPI row, positions with stop-to-target meters, signals, trades. */
:root{color-scheme:light dark;--bg:light-dark(#ffffff,#101418);--ink:light-dark(#101418,#eef1f4);--mut:light-dark(#5b6672,#97a2ae);
--line:light-dark(#e4e8ec,#252c34);--card:light-dark(#f5f7f9,#171d24);--y:#ffd84a;--up:light-dark(#0f8a4f,#3ccf86);--dn:light-dark(#c62f2f,#ff6b6b)}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 Manrope,system-ui,sans-serif;overflow-x:clip}
.band{padding:clamp(20px,4vw,48px) max(5vw,16px);max-width:1240px;margin:auto}
h1{font-size:clamp(28px,4.4vw,44px);line-height:1.08;font-weight:800;margin:0 0 8px;text-wrap:balance}
h2{font-size:20px;margin:36px 0 10px;font-weight:800}
.sub{color:var(--mut);font-size:14px;display:flex;flex-wrap:wrap;gap:6px 16px}
.pill{display:inline-block;padding:1px 10px;border-radius:99px;background:var(--card);border:1px solid var(--line);font-weight:600;color:var(--ink)}
.hero{display:grid;grid-template-columns:minmax(0,280px) minmax(0,1fr);gap:18px;margin-top:22px;align-items:stretch}
.slab{background:var(--y);color:#101418;border-radius:14px;padding:22px;display:flex;flex-direction:column;justify-content:space-between;gap:14px}
.slab .lbl{font-size:14px;font-weight:600}.slab .big{font-size:clamp(38px,6vw,54px);font-weight:800;line-height:1;white-space:nowrap}
.slab .small{font-size:14px}
.figbox{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px 14px 8px}
.figcap{font-size:14px;color:var(--mut);margin:0 4px 6px}
.fig{position:relative;min-height:260px}.fig>svg{position:absolute;inset:0;width:100%;height:100%}
.kpis{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin-top:14px}
.kpi{border:1px solid var(--line);border-radius:12px;padding:12px 14px}.kpi span{font-size:13px;color:var(--mut)}.kpi b{display:block;font-size:22px;white-space:nowrap}
.note{margin-top:14px;padding:12px 14px;border-radius:12px;background:var(--card);font-size:15px}
table{width:100%;border-collapse:collapse;font-size:15px}
th{font-size:13px;color:var(--mut);font-weight:600;text-align:left;padding:8px 10px;border-bottom:1px solid var(--line)}
td{padding:10px;border-bottom:1px solid var(--line);vertical-align:middle}
td.n,th.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.up{color:var(--up)}.dn{color:var(--dn)}.empty{color:var(--mut);padding:14px 0}
.meter{position:relative;height:8px;border-radius:99px;background:linear-gradient(90deg,var(--dn) 0,var(--line) 35%,var(--line) 65%,var(--up) 100%);min-width:120px}
.meter i{position:absolute;top:-4px;width:3px;height:16px;border-radius:2px;background:var(--ink)}
.meter i.e{background:var(--mut);opacity:.7}
.ml{display:flex;justify-content:space-between;font-size:12px;color:var(--mut);margin-top:4px;white-space:nowrap}
.tag{font-size:13px;font-weight:700;padding:2px 8px;border-radius:6px;background:var(--card)}
.bt{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:10px}.bt .kpi:first-child{grid-column:span 2}.bt .kpi b{white-space:normal;font-size:20px}
details{margin-top:30px;color:var(--mut);font-size:14px}summary{cursor:pointer;font-weight:600;color:var(--ink);min-height:44px;display:flex;align-items:center}
.scroll{overflow-x:auto}
@media(max-width:760px){.hero{grid-template-columns:minmax(0,1fr)}.kpis{grid-template-columns:repeat(2,minmax(0,1fr))}.bt{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:600px){.stack td.n{text-align:start}}
@media(max-width:600px){table{font-size:14px}.stack thead{display:none}.stack tr{display:grid;padding-block:10px;border-bottom:1px solid var(--line)}
.stack td{display:flow-root;border:0;padding:3px 0;padding-inline-start:7.5em;text-align:start}
.stack td::before{content:attr(data-l);float:inline-start;width:7em;margin-inline-start:-7.5em;color:var(--mut);font-size:13px}.stack td:empty{display:none}}
</style></head><body>
<main class="band">
  <h1 id="title"></h1>
  <div class="sub"><span class="pill">Paper · fake money</span><span id="upd"></span><span id="trend"></span></div>

  <section class="hero">
    <div class="slab"><div class="lbl">Total P&amp;L</div><div class="big" id="total"></div><div class="small" id="split"></div></div>
    <div class="figbox"><p class="figcap" id="cap"></p><div class="fig"><svg id="chart" role="img" aria-label="Equity curve"></svg></div></div>
  </section>
  <div class="kpis" id="kpis"></div>
  <div class="note" id="note"></div>

  <h2>Open positions</h2><div id="open"></div>
  <h2>Today's signals</h2><div id="sig"></div>
  <h2>Closed trades</h2><div id="closed"></div>

  <h2>Backtest of these rules</h2>
  <div class="bt" id="bt"></div>
  <details><summary>Strategy rules</summary><p id="rules"></p></details>
</main>
<script>
{
const D = __DATA__;
const $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const inr = v => (v < 0 ? '−₹' : '₹') + Math.abs(Math.round(v)).toLocaleString('en-IN');
const cls = v => v > 0 ? 'up' : v < 0 ? 'dn' : '';
const px = v => Number(v).toLocaleString('en-IN', {minimumFractionDigits: 2, maximumFractionDigits: 2});
const k = D.kpi;

$('title').textContent = D.title;
$('upd').textContent = 'Updated ' + D.updated;
$('trend').textContent = 'NIFTY 50 trend: ' + (D.trend ? 'up (buying allowed)' : 'down (no new buys)');
$('total').textContent = inr(k.total);
$('split').textContent = `Booked ${inr(k.booked)} · Open ${inr(k.open)}`;
$('note').textContent = D.note;
$('rules').textContent = D.rules;
$('kpis').innerHTML = [['Closed trades', k.closed], ['Win rate', k.winrate], ['Open positions', `${k.positions} / ${k.max_positions}`], ['Risk per trade', inr(k.risk)]]
  .map(([a, b]) => `<div class="kpi"><span>${esc(a)}</span><b>${esc(b)}</b></div>`).join('');

const table = (cols, rows, empty, stack = true) => rows.length
  ? `<table class="${stack ? 'stack' : ''}"><thead><tr>${cols.map(c => `<th class="${c[1] || ''}">${esc(c[0])}</th>`).join('')}</tr></thead><tbody>${rows.join('')}</tbody></table>`
  : `<div class="empty">${esc(empty)}</div>`;

$('open').innerHTML = table([['Stock'], ['Qty', 'n'], ['Bought', 'n'], ['Now', 'n'], ['Stop → target'], ['Days', 'n'], ['P&L', 'n']],
  D.open.map(t => {
    const span = t.target - t.stop, pos = v => Math.max(0, Math.min(100, (v - t.stop) / span * 100));
    return `<tr><td><b>${esc(t.sym)}</b></td><td class="n">${esc(t.qty)}</td><td class="n">${px(t.entry)}</td><td class="n">${px(t.ltp)}</td>
    <td><div class="meter"><i class="e" style="left:${pos(t.entry)}%"></i><i style="left:${pos(t.ltp)}%"></i></div><div class="ml"><span>${px(t.stop)}</span><span>${px(t.target)}</span></div></td>
    <td class="n">${esc(t.days)}/${esc(t.max_days)}</td><td class="n ${cls(t.pnl)}"><b>${inr(t.pnl)}</b></td></tr>`;
  }), 'No open positions.');

$('sig').innerHTML = table([['Stock'], ['Price', 'n'], ['Stop', 'n'], ['Target', 'n'], ['Qty', 'n'], ['Result'], ['Why']],
  D.signals.map(s => `<tr><td><b>${esc(s.sym)}</b></td><td class="n">${px(s.price)}</td><td class="n">${px(s.stop)}</td><td class="n">${px(s.target)}</td><td class="n">${esc(s.qty)}</td>
  <td><span class="tag ${s.status === 'TAKEN' ? 'up' : ''}">${esc(s.status === 'TAKEN' ? 'Bought' : 'Skipped')}</span></td><td>${esc(s.why)}</td></tr>`),
  D.note_signals);

$('closed').innerHTML = table([['Closed'], ['Stock'], ['Bought', 'n'], ['Sold', 'n'], ['Reason'], ['P&L', 'n']],
  D.closed.map(t => `<tr><td>${esc(t.date)}</td><td><b>${esc(t.sym)}</b></td><td class="n">${px(t.entry)}</td><td class="n">${px(t.exit)}</td><td>${esc(t.reason)}</td><td class="n ${cls(t.pnl)}"><b>${inr(t.pnl)}</b></td></tr>`),
  'No closed trades yet.');

for (const tb of document.querySelectorAll('table.stack')) {
  const heads = [...tb.rows[0].cells].map(c => c.textContent);
  for (const r of [...tb.rows].slice(1)) [...r.cells].forEach((c, i) => c.dataset.l = heads[i] || '');
}

const b = D.bt;
$('bt').innerHTML = b ? [['Period', b.period], ['Trades', b.trades], ['Win rate', b.win], ['P&L', inr(b.pnl)], ['Worst dip', inr(b.dd)]]
  .map(([a, v]) => `<div class="kpi"><span>${esc(a)}</span><b>${esc(v)}</b></div>`).join('') : '<div class="empty">No backtest saved.</div>';

const usePaper = D.paper_curve.length >= 2;
const curve = usePaper ? D.paper_curve : (b ? b.curve : []);
$('cap').textContent = usePaper ? 'Paper P&L over time' : 'No closed paper trades yet. Showing the backtest of the same rules (₹1,000 risk per trade).';

const svg = $('chart');
const draw = () => {
  const W = svg.clientWidth, H = svg.clientHeight;
  if (!W || curve.length < 2) { svg.innerHTML = ''; return; }
  const small = W < 520, L = small ? 8 : 64, R = 12, T = 14, B = small ? 22 : 28;
  const ys = curve.map(p => p[1]), lo = Math.min(0, ...ys), hi = Math.max(0, ...ys), rng = (hi - lo) || 1;
  const x = i => L + i / (curve.length - 1) * (W - L - R), y = v => T + (hi - v) / rng * (H - T - B);
  const pts = curve.map((p, i) => `${x(i).toFixed(1)},${y(p[1]).toFixed(1)}`).join(' ');
  const last = ys[ys.length - 1], col = last >= 0 ? 'var(--up)' : 'var(--dn)';
  const lbl = (v, yy) => small ? '' : `<text x="${L - 8}" y="${yy + 4}" text-anchor="end" font-size="12" fill="var(--mut)">${esc(inr(v))}</text>`;
  svg.innerHTML = `
    <line x1="${L}" x2="${W - R}" y1="${y(0)}" y2="${y(0)}" stroke="var(--mut)" stroke-dasharray="3 4" opacity=".6"/>
    <polygon points="${x(0)},${y(0)} ${pts} ${x(curve.length - 1)},${y(0)}" fill="${col}" opacity=".12"/>
    <polyline points="${pts}" fill="none" stroke="${col}" stroke-width="2.2" stroke-linejoin="round"/>
    <circle cx="${x(curve.length - 1)}" cy="${y(last)}" r="4" fill="${col}"/>
    ${lbl(hi, y(hi))}${lbl(lo, y(lo))}${hi > 0 && lo < 0 ? lbl(0, y(0)) : ''}
    <text x="${L}" y="${H - 6}" font-size="12" fill="var(--mut)">${esc(curve[0][0])}</text>
    <text x="${W - R}" y="${H - 6}" font-size="12" fill="var(--mut)" text-anchor="end">${esc(curve[curve.length - 1][0])}</text>`;
};
const ro = new ResizeObserver(draw); ro.observe(svg);
}
</script></body></html>
"""


def render(data):
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return TEMPLATE.replace("__DATA__", blob)


def backtest_summary(csv_path):
    """Read a backtest trade list (from backtest.py) into the dashboard's backtest block."""
    import pandas as pd
    try:
        df = pd.read_csv(csv_path)
    except FileNotFoundError:
        return None
    if df.empty:
        return None
    df["d"] = pd.to_datetime(df["exit_ts"], utc=True).dt.tz_convert("Asia/Kolkata")
    df = df.sort_values("d")
    eq = df["pnl"].cumsum()
    first = pd.to_datetime(df["entry_ts"], utc=True).min().tz_convert("Asia/Kolkata")
    return {
        "period": f"{first:%b %Y} – {df['d'].iloc[-1]:%b %Y}",
        "trades": int(len(df)),
        "win": f"{(df['pnl'] > 0).mean() * 100:.0f}%",
        "pnl": float(eq.iloc[-1]),
        "dd": float((eq - eq.cummax()).min()),
        "curve": [[d.strftime("%d %b %y"), round(float(v))] for d, v in zip(df["d"], eq)],
    }
