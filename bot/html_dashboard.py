"""Builds the self-contained HTML dashboard comparing both paper bots (docs/index.html)."""
import json

TEMPLATE = r"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AutoTrader Paper</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;600;700;800&display=swap" rel="stylesheet">
<style>
/* VOICE: a broker's end-of-day sheet comparing two strategies: plain, exact.
   IDEA: two scorecards side by side, like a head-to-head league table.
   PICTURE: both bots' P&L lines on one chart; the leader's card on a yellow slab.
   COLOUR and TYPE: white / ink #101418, one yellow slab, slate; bot A ink, bot B blue; green/red for gains/losses. Manrope.
   LAYOUT: title with the finding, two bot cards, chart, positions, signals, trades, backtest. */
:root{color-scheme:light dark;--bg:light-dark(#ffffff,#101418);--ink:light-dark(#101418,#eef1f4);--mut:light-dark(#5b6672,#97a2ae);
--line:light-dark(#e4e8ec,#252c34);--card:light-dark(#f5f7f9,#171d24);--y:#ffd84a;--up:light-dark(#0f8a4f,#3ccf86);--dn:light-dark(#c62f2f,#ff6b6b);--b2:light-dark(#2563c9,#7aa7ff)}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 Manrope,system-ui,sans-serif;overflow-x:clip}
.band{padding:clamp(20px,4vw,44px) max(5vw,16px);max-width:1240px;margin:auto}
h1{font-size:clamp(26px,4vw,40px);line-height:1.1;font-weight:800;margin:0 0 8px;text-wrap:balance}
h2{font-size:20px;margin:34px 0 10px;font-weight:800}
.sub{color:var(--mut);font-size:14px;display:flex;flex-wrap:wrap;gap:6px 16px}
.pill{padding:1px 10px;border-radius:99px;background:var(--card);border:1px solid var(--line);font-weight:700;color:var(--ink)}
.bots{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px;margin-top:18px}
.bot{border:1px solid var(--line);border-radius:14px;overflow:hidden}
.bot .top{padding:16px 18px;background:var(--card)}.bot.lead .top{background:var(--y);color:#101418}
.bot .name{font-weight:800;display:flex;align-items:center;gap:8px}.bot .name i{width:12px;height:12px;border-radius:3px;display:inline-block}
.bot .big{font-size:clamp(32px,5vw,46px);font-weight:800;line-height:1.1;white-space:nowrap}
.bot .small{font-size:14px}.bot .note{font-size:13px;margin-top:6px;opacity:.85}
.kv{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:1px;background:var(--line)}
.kv div{background:var(--bg);padding:10px 14px}.kv span{display:block;font-size:12px;color:var(--mut)}.kv b{font-size:17px;white-space:nowrap}
.figbox{border:1px solid var(--line);border-radius:14px;padding:14px 14px 8px;margin-top:14px}
.figcap{font-size:14px;color:var(--mut);margin:0 4px 6px;display:flex;flex-wrap:wrap;gap:4px 16px}
.figcap i{display:inline-block;width:14px;height:3px;border-radius:2px;margin-right:6px;vertical-align:middle}
.fig{position:relative;min-height:240px}.fig>svg{position:absolute;inset:0;width:100%;height:100%}
table{width:100%;border-collapse:collapse;font-size:15px}
th{font-size:13px;color:var(--mut);font-weight:600;text-align:left;padding:8px 10px;border-bottom:1px solid var(--line);white-space:nowrap}
td{padding:9px 10px;border-bottom:1px solid var(--line);vertical-align:middle}
td.n,th.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.up{color:var(--up)}.dn{color:var(--dn)}.empty{color:var(--mut);padding:12px 0}
.tag{font-size:12px;font-weight:800;padding:2px 8px;border-radius:6px;white-space:nowrap;background:var(--card)}
.tA{background:#101418;color:#fff}.tB{background:var(--b2);color:#fff}
.bt{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
.btc{border:1px solid var(--line);border-radius:12px;padding:12px 14px;font-size:15px}.btc b{font-size:20px;display:block}
.warn{margin-top:10px;padding:12px 14px;border-radius:12px;background:light-dark(#fff4cc,#2b2510);font-size:15px}
details{margin-top:28px;color:var(--mut);font-size:14px}summary{cursor:pointer;font-weight:700;color:var(--ink);min-height:44px;display:flex;align-items:center}
@media(max-width:760px){.bots,.bt{grid-template-columns:minmax(0,1fr)}}
@media(max-width:600px){table{font-size:14px}.stack thead{display:none}.stack tr{display:grid;padding-block:10px;border-bottom:1px solid var(--line)}
.stack td{display:flow-root;border:0;padding:3px 0;padding-inline-start:7em;text-align:start}.stack td.n{text-align:start}
.stack td::before{content:attr(data-l);float:inline-start;width:6.6em;margin-inline-start:-7em;color:var(--mut);font-size:13px}.stack td:empty{display:none}}
</style></head><body>
<main class="band">
  <h1 id="title"></h1>
  <div class="sub"><span class="pill">Paper · fake money</span><span id="upd"></span><span id="trend"></span></div>
  <nav class="sub" style="margin-top:8px"><a href="../" style="color:var(--b2);font-weight:700">← Overview</a><a href="scanner.html" style="color:var(--b2);font-weight:700">Stock scanner</a><a id="other" style="color:var(--b2);font-weight:700"></a><a href="control.html" id="ctl" style="color:var(--b2);font-weight:700">Control panel</a></nav>
  <section class="bots" id="bots"></section>
  <div class="figbox"><div class="figcap" id="cap"></div><div class="fig"><svg id="chart" role="img" aria-label="P&L of both bots over time"></svg></div></div>
  <h2>Open positions</h2><div id="open"></div>
  <h2>Today's signals</h2><div id="sig"></div>
  <h2>Closed trades</h2><div id="closed"></div>
  <h2>What the backtest said <span id="btp" style="font-size:14px;color:var(--mut);font-weight:600"></span></h2>
  <div class="bt" id="bt"></div>
  <div class="warn" id="btw"></div>
  <details><summary>Rules both bots follow</summary><p id="rules"></p></details>
</main>
<script>
{
const D = __DATA__;
const $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const CUR = D.cur || '₹', DEC = CUR === '$' ? 2 : 0;
const inr = v => (v < 0 ? '−' : '') + CUR + Math.abs(v).toLocaleString(CUR === '$' ? 'en-US' : 'en-IN', {minimumFractionDigits: DEC, maximumFractionDigits: DEC});
const cls = v => v > 0 ? 'up' : v < 0 ? 'dn' : '';
const px = v => Number(v).toLocaleString('en-IN', {minimumFractionDigits: 2, maximumFractionDigits: 2});
const COL = ['var(--ink)', 'var(--b2)'];
const tag = name => `<span class="tag ${name === D.bots[0].name ? 'tA' : 'tB'}">${esc(name)}</span>`;

$('title').textContent = D.title;
$('upd').textContent = 'Updated ' + D.updated;
$('trend').textContent = D.trend == null ? '' : (D.index_name || 'Index') + ' trend: ' + (D.trend ? 'up (buying allowed)' : 'down (no new buys)');
$('other').href = D.other; $('other').textContent = '→ ' + D.other_name;
$('ctl').href = '../control.html';
$('btp').textContent = D.bt_period || ''; $('btw').innerHTML = D.bt_warn || '';
$('rules').textContent = D.rules;
const lead = Math.round(D.bots[0].kpi.total) === Math.round(D.bots[1].kpi.total) ? -1 : D.bots[0].kpi.total > D.bots[1].kpi.total ? 0 : 1;
$('bots').innerHTML = D.bots.map((b, i) => `<div class="bot ${i === lead ? 'lead' : ''}"><div class="top">
  <div class="name"><i style="background:${COL[i]}"></i>${esc(b.name)}${i === lead ? ' · ahead' : ''}</div>
  <div class="big">${inr(b.kpi.total)}</div><div class="small">Booked ${inr(b.kpi.booked)} · Open ${inr(b.kpi.open)}</div>
  <div class="note">Last run ${esc(b.ran)}: ${esc(b.note)}</div></div>
  <div class="kv"><div><span>Cash left</span><b>${inr(b.kpi.cash)}</b></div><div><span>Stocks held</span><b>${b.kpi.positions} / ${b.kpi.max}</b></div><div><span>Closed · win rate</span><b>${b.kpi.closed} · ${esc(b.kpi.winrate)}</b></div></div></div>`).join('');

const table = (cols, rows, empty) => rows.length
  ? `<table class="stack"><thead><tr>${cols.map(c => `<th class="${c[1] || ''}">${esc(c[0])}</th>`).join('')}</tr></thead><tbody>${rows.join('')}</tbody></table>`
  : `<div class="empty">${esc(empty)}</div>`;
$('open').innerHTML = table([['Bot'], ['Stock'], ['Qty', 'n'], ['Invested', 'n'], ['Bought', 'n'], ['Now', 'n'], ['Stop', 'n'], ['Target', 'n'], ['Days', 'n'], ['P&L', 'n']],
  D.open.map(t => `<tr><td>${tag(t.bot)}</td><td><b>${esc(t.sym)}</b></td><td class="n">${esc(+Number(t.qty).toFixed(4))}</td><td class="n">${inr(t.invest)}</td><td class="n">${px(t.entry)}</td><td class="n">${px(t.ltp)}</td><td class="n">${px(t.stop)}</td><td class="n">${px(t.target)}</td><td class="n">${esc(t.days)}/${esc(t.max_days)}</td><td class="n ${cls(t.pnl)}"><b>${inr(t.pnl)}</b></td></tr>`),
  'No open positions.');
$('sig').innerHTML = table([['Bot'], ['Time'], ['Stock'], ['Price', 'n'], ['Qty', 'n'], ['Result'], ['Why']],
  D.signals.map(s => `<tr><td>${tag(s.bot)}</td><td>${esc(s.time)}</td><td><b>${esc(s.sym)}</b></td><td class="n">${px(s.price)}</td><td class="n">${esc(+Number(s.qty).toFixed(4))}</td><td class="${s.status === 'TAKEN' ? 'up' : ''}"><b>${s.status === 'TAKEN' ? 'Bought' : 'Skipped'}</b></td><td>${esc(s.why)}</td></tr>`),
  'No signals yet today.');
$('closed').innerHTML = table([['Bot'], ['Closed'], ['Stock'], ['Bought', 'n'], ['Sold', 'n'], ['Reason'], ['P&L', 'n']],
  D.closed.map(t => `<tr><td>${tag(t.bot)}</td><td>${esc(t.date)}</td><td><b>${esc(t.sym)}</b></td><td class="n">${px(t.entry)}</td><td class="n">${px(t.exit)}</td><td>${esc(t.reason)}</td><td class="n ${cls(t.pnl)}"><b>${inr(t.pnl)}</b></td></tr>`),
  'No closed trades yet.');
for (const tb of document.querySelectorAll('table.stack')) { const h = [...tb.rows[0].cells].map(c => c.textContent); for (const r of [...tb.rows].slice(1)) [...r.cells].forEach((c, i) => c.dataset.l = h[i] || ''); }
$('bt').innerHTML = D.bt.map(b => `<div class="btc">${tag(b.name)}<b class="${cls(b.pnl)}" style="margin-top:6px">${inr(b.pnl)} <span style="font-size:14px;color:var(--mut);font-weight:600">(${esc(b.peryr)} a year)</span></b>${esc(b.trades)} trades · ${esc(b.win)} winners</div>`).join('');

const names = D.bots.map(b => b.name), series = names.map(n => D.curves[n] || []);
const has = series.some(s => s.length);
$('cap').innerHTML = has ? names.map((n, i) => `<span><i style="background:${COL[i]}"></i>${esc(n)}: booked P&L over time</span>`).join('') : '<span>The P&L lines appear here once the bots close their first trades.</span>';
const svg = $('chart');
const draw = () => {
  const W = svg.clientWidth, H = svg.clientHeight; if (!W) return;
  if (!has) { svg.innerHTML = `<line x1="0" x2="${W}" y1="${H / 2}" y2="${H / 2}" stroke="var(--line)" stroke-width="2" stroke-dasharray="6 6"/><text x="${W / 2}" y="${H / 2 - 12}" text-anchor="middle" font-size="14" fill="var(--mut)">${esc(inr(0))}, waiting for first closed trades</text>`; return; }
  const dates = [...new Set(series.flat().map(p => p[0]))].sort();
  const vals = series.flat().map(p => p[1]).concat([0]);
  const lo = Math.min(...vals), hi = Math.max(...vals), rg = (hi - lo) || 1, small = W < 520, L = small ? 8 : 62, R = 12, T = 12, B = 24;
  const x = d => L + (dates.length < 2 ? 0.5 : dates.indexOf(d) / (dates.length - 1)) * (W - L - R), y = v => T + (hi - v) / rg * (H - T - B);
  const lines = series.map((s, i) => { if (!s.length) return ''; const pts = [[dates[0], 0], ...s];
    return `<polyline points="${pts.map(p => `${x(p[0]).toFixed(1)},${y(p[1]).toFixed(1)}`).join(' ')}" fill="none" stroke="${COL[i]}" stroke-width="2.2" stroke-linejoin="round"/><circle cx="${x(s[s.length - 1][0])}" cy="${y(s[s.length - 1][1])}" r="4" fill="${COL[i]}"/>`; }).join('');
  const lbl = v => small ? '' : `<text x="${L - 8}" y="${y(v) + 4}" text-anchor="end" font-size="12" fill="var(--mut)">${esc(inr(v))}</text>`;
  svg.innerHTML = `<line x1="${L}" x2="${W - R}" y1="${y(0)}" y2="${y(0)}" stroke="var(--mut)" stroke-dasharray="3 4" opacity=".6"/>${lines}${lbl(hi)}${lo < 0 ? lbl(lo) : ''}
    <text x="${L}" y="${H - 6}" font-size="12" fill="var(--mut)">${esc(dates[0])}</text><text x="${W - R}" y="${H - 6}" font-size="12" fill="var(--mut)" text-anchor="end">${esc(dates[dates.length - 1])}</text>`;
};
const ro = new ResizeObserver(draw); ro.observe(svg);
}
</script></body></html>
"""


def render(data):
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return TEMPLATE.replace("__DATA__", blob)


HUB = r"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AutoTrader Overview</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;600;700;800&display=swap" rel="stylesheet">
<style>
/* VOICE: a two-market scoreboard: plain and exact.
   IDEA: two exchange boards hung side by side, each with its own clock.
   PICTURE: two market panels with a live open/closed clock; the combined total on a yellow slab.
   COLOUR and TYPE: white / ink #101418, yellow slab, slate; green/red for gains/losses. Manrope.
   LAYOUT: total first, then India | US panels, then links. */
:root{color-scheme:light dark;--bg:light-dark(#ffffff,#101418);--ink:light-dark(#101418,#eef1f4);--mut:light-dark(#5b6672,#97a2ae);
--line:light-dark(#e4e8ec,#252c34);--card:light-dark(#f5f7f9,#171d24);--y:#ffd84a;--up:light-dark(#0f8a4f,#3ccf86);--dn:light-dark(#c62f2f,#ff6b6b);--b2:light-dark(#2563c9,#7aa7ff)}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 Manrope,system-ui,sans-serif;overflow-x:clip}
main{max-width:1100px;margin:auto;padding:clamp(18px,4vw,44px) max(5vw,16px)}
h1{font-size:clamp(26px,4vw,40px);line-height:1.1;margin:0 0 8px;font-weight:800;text-wrap:balance}
.sub{color:var(--mut);font-size:14px}.sub a,.lnk{color:var(--b2);font-weight:700}
.slab{background:var(--y);color:#101418;border-radius:14px;padding:18px 20px;margin-top:16px;display:flex;flex-wrap:wrap;gap:10px 30px;align-items:baseline}
.slab .big{font-size:clamp(34px,6vw,52px);font-weight:800;line-height:1;white-space:nowrap}.slab .lb{font-size:14px;font-weight:700}
.mk{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px;margin-top:14px}
.p{border:1px solid var(--line);border-radius:14px;overflow:hidden;display:flex;flex-direction:column}
.p .hd{padding:14px 16px;background:var(--card);display:flex;justify-content:space-between;gap:10px;align-items:center}
.p .hd b{font-size:20px}.st{font-size:13px;font-weight:800;padding:2px 9px;border-radius:99px;white-space:nowrap}
.st.on{background:var(--up);color:#fff}.st.off{background:var(--line);color:var(--mut)}
.p .tot{padding:14px 16px 4px}.p .tot .v{font-size:32px;font-weight:800;white-space:nowrap}
.bot{display:flex;justify-content:space-between;gap:10px;padding:10px 16px;border-top:1px solid var(--line);font-size:15px}
.bot .s{font-size:12px;color:var(--mut)}
.pos{padding:8px 16px 12px;font-size:14px}.pos div{display:flex;flex-wrap:wrap;justify-content:space-between;gap:0 8px;padding:4px 0}
.p .ft{margin-top:auto;padding:12px 16px;border-top:1px solid var(--line)}
.up{color:var(--up)}.dn{color:var(--dn)}
@media(max-width:720px){.mk{grid-template-columns:minmax(0,1fr)}}
</style></head><body><main>
<h1 id="title"></h1>
<div class="sub">Paper trading · fake money · ₹20,000 per market, split the same way in both · <a href="control.html">Control panel</a></div>
<div class="slab"><div><div class="lb">Total P&amp;L, both markets</div><div class="big" id="total"></div></div><div class="lb" id="split"></div></div>
<section class="mk" id="mk"></section>
<p class="sub" id="fx" style="margin-top:16px"></p>
<script>
{
const D = __DATA__;
const $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt = (v, cur) => { const d = cur === '$' ? 2 : 0; return (v < 0 ? '−' : '') + cur + Math.abs(v).toLocaleString(cur === '$' ? 'en-US' : 'en-IN', {minimumFractionDigits: d, maximumFractionDigits: d}); };
const cls = v => v > 0 ? 'up' : v < 0 ? 'dn' : '';
const toInr = (v, cur) => cur === '$' ? v * D.fx : v;
const isOpen = m => { const p = Object.fromEntries(new Intl.DateTimeFormat('en-GB', {timeZone: m.tz, weekday: 'short', hour: '2-digit', minute: '2-digit', hour12: false}).formatToParts(new Date()).map(x => [x.type, x.value]));
  const t = (+p.hour) * 60 + (+p.minute), [oh, om] = m.open.split(':'), [ch, cm] = m.close.split(':');
  return !['Sat', 'Sun'].includes(p.weekday) && t >= oh * 60 + +om && t < ch * 60 + +cm; };
let grand = 0; const parts = [];
$('mk').innerHTML = D.markets.map(m => {
  const tot = m.bots.reduce((a, b) => a + ((b.kpi && b.kpi.total) || b.booked || 0), 0);
  grand += toInr(tot, m.cur); parts.push(`${m.name} ${fmt(toInr(tot, m.cur), '₹')}`);
  const on = isOpen(m);
  const bots = m.bots.map(b => { const k = b.kpi || {}; const v = k.total ?? b.booked ?? 0;
    return `<div class="bot"><div><b>${esc(b.name)}</b><div class="s">${esc(k.positions ?? b.positions.length)}/3 stocks · ${esc(k.closed ?? b.closed ?? 0)} closed · ran ${esc(b.last_run)}</div><div class="s">${esc(b.note || '')}</div></div><b class="${cls(v)}">${fmt(v, m.cur)}</b></div>`; }).join('');
  const pos = m.bots.flatMap(b => b.positions.map(p => ({...p, bot: b.name})));
  return `<div class="p"><div class="hd"><div><b>${esc(m.name)}</b><div class="sub">${esc(m.index)} · ${esc(m.open)}–${esc(m.close)} local</div></div><span class="st ${on ? 'on' : 'off'}">${on ? 'Open now' : 'Closed'}</span></div>
    <div class="tot"><div class="sub">Each bot has ${fmt(m.capital, m.cur)}${m.cur === '$' ? ` (≈ ₹${Math.round(m.capital * D.fx).toLocaleString('en-IN')})` : ''}</div><div class="v ${cls(tot)}">${fmt(tot, m.cur)}${m.cur === '$' ? ` <span class="sub">≈ ${fmt(toInr(tot, '$'), '₹')}</span>` : ''}</div></div>
    ${bots}
    <div class="pos">${pos.length ? pos.map(p => `<div><span><b>${esc(p.sym)}</b> ×${esc(+Number(p.qty).toFixed(4))} · ${esc(p.bot.replace(' bot', ''))}</span><span class="sub">bought ${esc(p.entry)} · stop ${esc(p.stop)} · target ${esc(p.target)}</span></div>`).join('') : '<span class="sub">No open positions.</span>'}</div>
    <div class="ft"><a class="lnk" href="${esc(m.link)}">${esc(m.name)} dashboard →</a> · <a class="lnk" href="${esc(m.link)}scanner.html">Stock scanner →</a> <span class="sub">· updated ${esc(m.updated)}</span></div></div>`;
}).join('');
$('total').textContent = fmt(grand, '₹'); $('total').className = 'big';
$('split').textContent = parts.join(' · ');
$('title').textContent = grand === 0 ? 'India and US bots, side by side' : `Both markets: ${fmt(grand, '₹')} so far`;
$('fx').textContent = `US amounts converted at ₹${D.fx} per $ (latest daily rate). Each market's own dashboard has full positions, signals and trades.`;
}
</script></main></body></html>"""


def render_hub(data):
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return HUB.replace("__DATA__", blob)
