"""HTML template for the per-market stock analysis page."""
import json

TEMPLATE = r"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="refresh" content="300">
<title>Stock scanner</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;600;700;800&display=swap" rel="stylesheet">
<style>
/* VOICE: a market-watch screen with the bot's checklist beside every stock: plain, exact.
   IDEA: the broker's watchlist, annotated by the bot.
   PICTURE: the index line on a yellow slab; each stock's gap-to-breakout bar and 3-month line.
   COLOUR and TYPE: white / ink #101418, one yellow slab, slate; green/red only for up/down. Manrope.
   LAYOUT: index + bot's view, the bot's plan, then the scanner list with tap-to-open chart and plan. */
:root{color-scheme:light dark;--bg:light-dark(#ffffff,#101418);--ink:light-dark(#101418,#eef1f4);--mut:light-dark(#5b6672,#97a2ae);
--line:light-dark(#e4e8ec,#252c34);--card:light-dark(#f5f7f9,#171d24);--y:#ffd84a;--up:light-dark(#0f8a4f,#3ccf86);--dn:light-dark(#c62f2f,#ff6b6b);--blue:light-dark(#2563c9,#7aa7ff)}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 Manrope,system-ui,sans-serif;overflow-x:clip}
.band{padding:clamp(18px,4vw,44px) max(5vw,16px);max-width:1240px;margin:auto}
h1{font-size:clamp(26px,4vw,40px);line-height:1.1;font-weight:800;margin:0 0 8px;text-wrap:balance}
h2{font-size:20px;margin:32px 0 10px;font-weight:800}
.sub{color:var(--mut);font-size:14px;display:flex;flex-wrap:wrap;gap:6px 14px;align-items:center}.sub a{color:var(--blue);font-weight:700}
.pill{display:inline-flex;align-items:center;gap:6px;padding:2px 10px;border-radius:99px;background:var(--card);border:1px solid var(--line);font-weight:700;color:var(--ink);font-size:13px}
.dot{width:8px;height:8px;border-radius:50%;background:var(--mut)}.dot.on{background:var(--up)}
.hero{display:grid;grid-template-columns:minmax(0,1.5fr) minmax(0,1fr);gap:14px;margin-top:18px}
.slab{background:var(--y);color:#101418;border-radius:14px;padding:18px 18px 10px;display:flex;flex-direction:column}
.slab .row{display:flex;flex-wrap:wrap;justify-content:space-between;gap:6px 14px;align-items:baseline}
.slab .lbl{font-size:14px;font-weight:700}.slab .big{font-size:clamp(34px,5.4vw,50px);font-weight:800;line-height:1;white-space:nowrap}
.slab .chg{font-weight:800;font-size:18px;white-space:nowrap}
.fig{position:relative;min-height:150px;margin-top:8px;flex:1}.fig>svg{position:absolute;inset:0;width:100%;height:100%}
.card{border:1px solid var(--line);border-radius:14px;padding:16px}
.card h3{margin:0 0 10px;font-size:15px}
.kv{display:flex;justify-content:space-between;gap:10px;padding:7px 0;border-bottom:1px solid var(--line);font-size:15px}.kv:last-child{border:0}
.kv span{color:var(--mut)}.kv b{text-align:right}
.ok{color:var(--up)}.no{color:var(--dn)}.muted{color:var(--mut)}
.alloc{display:flex;height:46px;border-radius:12px;overflow:hidden;border:1px solid var(--line);margin:10px 0 6px}
.alloc div{display:flex;align-items:center;justify-content:center;font-size:13px;font-weight:700;padding:0 6px;text-align:center;line-height:1.2}
.alloc .slot{background:var(--y);color:#101418;border-right:2px solid var(--bg)}.alloc .cash{background:var(--card);color:var(--mut)}
.steps{counter-reset:s;list-style:none;padding:0;margin:14px 0 0;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}
.steps li{border:1px solid var(--line);border-radius:12px;padding:12px 14px 12px 50px;position:relative;font-size:15px}
.steps li::before{counter-increment:s;content:counter(s);position:absolute;left:14px;top:12px;width:26px;height:26px;border-radius:50%;background:#101418;color:#fff;font-weight:800;font-size:14px;display:flex;align-items:center;justify-content:center}
.steps b{display:block;margin-bottom:2px}
.counts{display:flex;flex-wrap:wrap;gap:8px;margin:4px 0 12px}
.chip{min-height:40px;padding:0 14px;border-radius:99px;border:1px solid var(--line);background:var(--bg);color:var(--ink);font:700 14px Manrope,sans-serif;cursor:pointer}
.chip[aria-pressed=true]{background:#101418;color:#fff;border-color:#101418}
:root[data-theme=dark] .chip[aria-pressed=true]{background:var(--y);color:#101418}
@media(prefers-color-scheme:dark){:root:not([data-theme=light]) .chip[aria-pressed=true]{background:var(--y);color:#101418;border-color:var(--y)}}
.chip:focus-visible,tr.row:focus-visible{outline:3px solid var(--blue);outline-offset:2px}
table{width:100%;border-collapse:collapse;font-size:15px}
th{font-size:13px;color:var(--mut);font-weight:600;text-align:left;padding:8px 10px;border-bottom:1px solid var(--line);white-space:nowrap}
td{padding:9px 10px;border-bottom:1px solid var(--line);vertical-align:middle}
.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
tr.row{cursor:pointer}tr.row:hover td{background:var(--card)}
.tag{display:inline-block;font-size:13px;font-weight:800;padding:2px 9px;border-radius:6px;white-space:nowrap}
.t-sig{background:var(--up);color:#fff}.t-vol{background:light-dark(#dff3e8,#173426);color:var(--up)}.t-near{background:var(--y);color:#101418}
.t-watch{background:var(--card);color:var(--ink)}.t-down{background:light-dark(#fbe4e4,#3a1c1c);color:var(--dn)}
.gap{display:flex;align-items:center;gap:8px;min-width:150px}.gap .bar{flex:1;height:8px;border-radius:99px;background:var(--line);position:relative;overflow:hidden}
.gap .bar i{position:absolute;left:0;top:0;bottom:0;border-radius:99px}.gap b{font-size:13px;width:52px;text-align:right;font-variant-numeric:tabular-nums}
.spk{width:96px;height:30px;display:block}
tr.detail>td{background:var(--card);padding:16px}
.dgrid{display:grid;grid-template-columns:minmax(0,1.6fr) minmax(0,1fr);gap:16px}
.cfig{position:relative;min-height:280px}.cfig>svg{position:absolute;inset:0;width:100%;height:100%}
.legend{display:flex;flex-wrap:wrap;gap:4px 14px;font-size:13px;color:var(--mut);margin-top:6px}.legend i{display:inline-block;width:14px;height:3px;vertical-align:middle;margin-right:5px;border-radius:2px}
.plan h4{margin:0 0 6px;font-size:16px}.plan p{margin:0 0 10px;font-size:15px}
.scn{display:grid;gap:8px;margin-top:8px}.scn div{display:flex;justify-content:space-between;gap:10px;padding:9px 12px;border-radius:10px;background:var(--bg);border:1px solid var(--line);font-size:15px}
.scn b{white-space:nowrap}
.empty{color:var(--mut);padding:12px 0}
details{margin-top:28px;color:var(--mut);font-size:14px}summary{cursor:pointer;font-weight:700;color:var(--ink);min-height:44px;display:flex;align-items:center}
@media(max-width:820px){.hero,.dgrid{grid-template-columns:minmax(0,1fr)}.steps{grid-template-columns:minmax(0,1fr)}}
@media(max-width:600px){table{font-size:14px}.stack thead{display:none}.stack tr{display:grid;padding-block:10px;border-bottom:1px solid var(--line)}
.stack td{display:flow-root;border:0;padding:3px 0;padding-inline-start:7.2em;text-align:start}
.stack td::before{content:attr(data-l);float:inline-start;width:6.8em;margin-inline-start:-7.2em;color:var(--mut);font-size:13px}.stack td:empty{display:none}
.stack td.n{text-align:start}.gap{min-width:0}.stack tr.detail td{padding:12px;display:block}.stack tr.detail td::before{display:none}}
</style></head><body>
<main class="band">
  <h1 id="title"></h1>
  <div class="sub"><span class="pill"><i class="dot" id="mdot"></i><span id="mstate"></span></span><span id="upd"></span>
    <a href="./">Dashboard</a><a href="../">Overview</a><a id="other"></a></div>
  <section class="hero">
    <div class="slab">
      <div class="row"><div><div class="lbl" id="ilbl"></div><div class="big" id="iprice">–</div></div><div class="chg" id="ichg"></div></div>
      <div class="fig"><svg id="spark" role="img" aria-label="Index, last 40 days"></svg></div>
    </div>
    <div class="card">
      <h3>What the bots see</h3>
      <div class="kv"><span>Market trend filter</span><b id="trend">–</b></div>
      <div class="kv"><span id="trendl"></span><b id="trendv">–</b></div>
      <div class="kv"><span>Breakouts now</span><b id="nsig">–</b></div>
      <div class="kv"><span>Near-close scan</span><b id="nscan"></b></div>
      <div class="kv"><span>Bots</span><b>Near-close + all-day (paper)</b></div>
    </div>
  </section>

  <h2>The bots' plan</h2>
  <div class="card">
    <p style="margin:0" id="plantext"></p>
    <div class="alloc" id="alloc"></div>
    <ol class="steps" id="steps"></ol>
  </div>

  <h2>Stock scanner</h2>
  <div class="sub">Buy rule: closes above its 20-day high, above its 50-day average, on 1.5× normal volume. Tap a stock for its chart and trade plan.</div>
  <div class="counts" id="chips" role="group" aria-label="Filter stocks" style="margin-top:10px"></div>
  <div id="scan"></div>
  <details><summary>How to read this page</summary>
  <p><b>Gap to breakout</b>: how far the price must rise to beat its 20-day high. <b>Volume</b>: today's volume so far vs the 20-day average; it builds through the day, so it looks low early. <b>Signal</b> = all rules met now; <b>Breakout, low volume</b> = price rule met, volume not yet; <b>Near</b> = within 2% and in an uptrend; <b>Watching</b> = uptrend, further away; <b>Downtrend</b> = below its 50-day average, never bought. The page refreshes every 5 minutes; the bots rebuild it every 15 minutes while they run. Prices from Yahoo Finance (may be delayed). Paper trading only. Not investment advice.</p></details>
</main>
<script>
{
const D = __DATA__;
const $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const US = D.cur === '$', LOC = US ? 'en-US' : 'en-IN';
const num = (v, d = 2) => Number(v).toLocaleString(LOC, {minimumFractionDigits: d, maximumFractionDigits: d});
const money = v => (v < 0 ? '−' : '') + D.cur + Math.abs(v).toLocaleString(LOC, {minimumFractionDigits: US ? 2 : 0, maximumFractionDigits: US ? 2 : 0});
const pct = v => (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v).toFixed(2) + '%';
const qtyTxt = q => US ? (+q).toFixed(4).replace(/0+$/, '').replace(/\.$/, '') : String(q);

/* header */
const parts = () => Object.fromEntries(new Intl.DateTimeFormat('en-GB', {timeZone: D.tz, weekday: 'short', hour: '2-digit', minute: '2-digit', hour12: false}).formatToParts(new Date()).map(p => [p.type, p.value]));
const p = parts(), mins = +p.hour * 60 + +p.minute, [oh, om] = D.open.split(':'), [ch, cm] = D.close.split(':');
const open = !['Sat', 'Sun'].includes(p.weekday) && mins >= oh * 60 + +om && mins < ch * 60 + +cm;
$('mstate').textContent = `${D.name} market ${open ? 'open' : 'closed'} · ${p.hour}:${p.minute} ${D.tzname}`;
$('mdot').className = 'dot' + (open ? ' on' : '');
$('upd').textContent = 'Analysis from ' + D.updated;
$('other').href = D.market === 'us' ? '../in/scanner.html' : '../us/scanner.html';
$('other').textContent = D.market === 'us' ? 'India scanner' : 'US scanner';
$('nscan').textContent = `${D.close_scan} ${D.tzname} daily`;

/* index */
const I = D.index;
$('ilbl').textContent = D.index_name + (I && I.live ? ' · today' : ' · last close');
if (I) {
  $('iprice').textContent = num(I.price);
  $('ichg').textContent = pct(I.chg);
  $('trend').innerHTML = I.up ? '<span class="ok">Up: buying allowed</span>' : '<span class="no">Down: no new buys</span>';
  $('trendl').textContent = D.index_name + ' vs 50-day average';
  $('trendv').textContent = `${num(I.price, 0)} vs ${num(I.ma50, 0)}`;
}
const svg = $('spark');
const drawSpark = () => {
  const W = svg.clientWidth, H = svg.clientHeight; if (!W || !I) return;
  const ys = I.closes, lo = Math.min(...ys, I.ma50), hi = Math.max(...ys, I.ma50), rg = (hi - lo) || 1, T = 6, B = 18;
  const x = i => i / (ys.length - 1) * W, y = v => T + (hi - v) / rg * (H - T - B);
  svg.innerHTML = `<line x1="0" x2="${W}" y1="${y(I.ma50)}" y2="${y(I.ma50)}" stroke="#101418" stroke-dasharray="3 4" opacity=".45"/>
    <text x="${W}" y="${y(I.ma50) - 4}" text-anchor="end" font-size="11" fill="#101418" opacity=".7">50-day avg</text>
    <polyline points="${ys.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(' ')}" fill="none" stroke="#101418" stroke-width="2.2" stroke-linejoin="round"/>
    <circle cx="${x(ys.length - 1)}" cy="${y(ys[ys.length - 1])}" r="4" fill="#101418"/>
    <text x="0" y="${H - 3}" font-size="11" fill="#101418" opacity=".7">${esc(I.dates[0])}</text><text x="${W}" y="${H - 3}" font-size="11" fill="#101418" opacity=".7" text-anchor="end">${esc(I.dates[I.dates.length - 1])}</text>`;
};
new ResizeObserver(drawSpark).observe(svg);

/* plan */
$('plantext').innerHTML = `Two paper bots, each with <b>${money(D.capital)}</b>${US ? ' (= ₹20,000)' : ''}. Each holds <b>at most 3 stocks</b> and puts <b>at most ${money(D.per_stock)}</b> in one; the rest stays in cash. Every trade risks <b>about ${money(D.risk)}</b> (1% of the money) and aims for <b>about ${money(D.risk * 2)}</b>.${D.fractional ? ' US brokers allow fractional shares, so even expensive stocks fit.' : ''} The <b>${esc(D.close_label.toLowerCase())}</b> buys once a day at ${esc(D.close_scan)}; the <b>all-day bot</b> checks every 15 minutes (${esc(D.allday_from)}–${esc(D.allday_until)}) and buys the moment a stock crosses its 20-day high.`;
$('alloc').innerHTML = `<div class="slot" style="flex:1">Stock 1<br>≤ ${money(D.per_stock)}</div><div class="slot" style="flex:1">Stock 2<br>≤ ${money(D.per_stock)}</div><div class="slot" style="flex:1">Stock 3<br>≤ ${money(D.per_stock)}</div><div class="cash" style="flex:.4">Cash</div>`;
$('steps').innerHTML = [
  ['Check the market', `Only buys while ${D.index_name} is above its 50-day average.`],
  ['Find breakouts', 'A stock above its 20-day high and above its own 50-day average.'],
  ['Size the trade', `Shares = ${money(D.risk)} ÷ (price − stop). Stop = 3 × the stock's average daily move.`],
  ['If price rises to the target', `Sells for about +${money(D.risk * 2)} (target = 2 × the risk).`],
  ['If price falls to the stop', `Sells for about −${money(D.risk)}. A gap down can make it worse.`],
  ['If neither in ' + D.max_days + ' trading days', "Sells at that day's price."],
].map(([a, b]) => `<li><b>${esc(a)}</b>${esc(b)}</li>`).join('');

/* scanner */
const STATUS = {sig: ['Signal', 't-sig'], vol: ['Breakout, low volume', 't-vol'], near: ['Near', 't-near'], watch: ['Watching', 't-watch'], down: ['Downtrend', 't-down']};
const rows = D.rows, c = {sig: 0, vol: 0, near: 0, watch: 0, down: 0};
rows.forEach(r => c[r.st]++);
$('nsig').textContent = `${c.sig} signal${c.sig === 1 ? '' : 's'} · ${c.vol} low-volume · ${c.near} near`;
$('title').textContent = I ? `${D.index_name} ${I.chg >= 0 ? 'up' : 'down'} ${Math.abs(I.chg).toFixed(1)}% · ${c.sig + c.vol} of ${rows.length} stocks above their 20-day high, ${c.near} near` : `${D.name} stock scanner`;
let filter = 'all', openSym = null;
const mini = r => {
  const pts = r.closes, lo = Math.min(...pts), hi = Math.max(...pts), rg = (hi - lo) || 1;
  const col = r.st === 'down' ? 'var(--dn)' : (r.st === 'sig' || r.st === 'vol') ? 'var(--up)' : 'var(--mut)';
  const yh = (28 - (r.hh20 - lo) / rg * 26).toFixed(1);
  return `<svg class="spk" viewBox="0 0 96 30" preserveAspectRatio="none" aria-hidden="true">${r.hh20 <= hi ? `<line x1="0" x2="96" y1="${yh}" y2="${yh}" stroke="#d9a800" stroke-width="1" stroke-dasharray="2 2"/>` : ''}<polyline points="${pts.map((v, i) => `${(i / (pts.length - 1) * 96).toFixed(1)},${(28 - (v - lo) / rg * 26).toFixed(1)}`).join(' ')}" fill="none" stroke="${col}" stroke-width="1.6"/></svg>`;
};
const detail = r => {
  const why = {
    sig: `It meets all the rules right now${I && !I.up ? ', but the market filter is down, so no buys today' : ''}. If it still does at ${D.close_scan}, the near-close bot buys.`,
    vol: `Price is above its 20-day high (${num(r.hh20)}), but volume is ${r.volx.toFixed(1)}× normal. It needs 1.5×.`,
    near: `It needs to rise ${Math.max(r.gap, 0.1).toFixed(1)}% to ${num(r.hh20)} and close there on strong volume.`,
    watch: `It is in an uptrend but ${r.gap.toFixed(1)}% below its breakout level of ${num(r.hh20)}.`,
    down: `It is below its 50-day average (${num(r.ma50)}). The bots don't buy falling stocks until they recover.`,
  }[r.st];
  const mf = I && !I.up && r.st !== 'down' && r.st !== 'sig' ? ` Today the market filter is down (${D.index_name} below its 50-day average), so the bots won't buy anything.` : '';
  const head = (r.st === 'sig' || r.st === 'vol') ? 'If a bot buys now' : `If it breaks out at ${num(r.entry)}`;
  const buy = r.qty > 0 ? `Buy <b>${esc(qtyTxt(r.qty))} share${r.qty == 1 ? '' : 's'}</b> at about ${num(r.entry)} = <b>${money(r.invest)}</b> (${(r.invest / D.capital * 100).toFixed(0)}% of the money).`
    : `Too expensive for this budget with whole shares, so the bots would skip it.`;
  return `<div class="dgrid"><div><div class="cfig"><svg id="big" role="img" aria-label="${esc(r.sym)} price chart"></svg></div>
    <div class="legend"><span><i style="background:var(--ink)"></i>Price</span><span><i style="background:var(--blue)"></i>50-day average</span><span><i style="background:#d9a800"></i>20-day high (buy level)</span><span><i style="background:var(--up)"></i>Target</span><span><i style="background:var(--dn)"></i>Stop</span></div></div>
    <div class="plan"><h4>${esc(r.sym)}: ${esc(STATUS[r.st][0])}</h4><p>${esc(why + mf)}</p><h4>${esc(head)}</h4><p>${buy}</p>
    ${r.qty > 0 ? `<div class="scn"><div><span>Rises to target ${num(r.target)}</span><b class="ok">+${money(r.gain)}</b></div><div><span>Falls to stop ${num(r.stop)}</span><b class="no">−${money(r.loss)}</b></div><div><span>Neither within ${D.max_days} trading days</span><b style="white-space:normal;text-align:right">Sold at that day's price</b></div></div>` : ''}
    <p style="margin-top:10px;font-size:13px" class="muted">After estimated charges. Stop = 3 × average daily move (${num(r.atr)}).</p></div></div>`;
};
const drawBig = () => {
  const s = document.getElementById('big'); const r = rows.find(x => x.sym === openSym); if (!s || !r) return;
  const W = s.clientWidth, H = s.clientHeight; if (!W) return;
  const vals = r.closes.concat(r.ma.filter(v => v != null), [r.stop, r.target, r.hh20]);
  const lo = Math.min(...vals), hi = Math.max(...vals), rg = (hi - lo) || 1, Rm = W < 520 ? 64 : 92, T = 10, B = 22, cw = W - Rm, n = r.closes.length;
  const x = i => i / (n - 1) * (cw - 8), y = v => T + (hi - v) / rg * (H - T - B);
  const line = (arr, col, w) => `<polyline points="${arr.map((v, i) => v == null ? null : `${x(i).toFixed(1)},${y(v).toFixed(1)}`).filter(Boolean).join(' ')}" fill="none" stroke="${col}" stroke-width="${w}" stroke-linejoin="round"/>`;
  let lastY = -99;
  const lv = [[r.target, 'var(--up)', 'Target'], [r.hh20, '#d9a800', 'Buy level'], [r.stop, 'var(--dn)', 'Stop']].sort((a, b) => b[0] - a[0]).map(([v, col, name]) => {
    const ly = Math.max(y(v) + 4, lastY + 26); lastY = ly;
    return `<line x1="0" x2="${cw}" y1="${y(v)}" y2="${y(v)}" stroke="${col}" stroke-width="1.4" stroke-dasharray="5 4"/><text x="${cw + 6}" y="${ly - 6}" font-size="11" fill="var(--mut)">${name}</text><text x="${cw + 6}" y="${ly + 7}" font-size="12" font-weight="700" fill="${col}">${esc(num(v, v >= 1000 ? 0 : 2))}</text>`;
  }).join('');
  s.innerHTML = `${lv}${line(r.ma, 'var(--blue)', 1.6)}${line(r.closes, 'var(--ink)', 2.2)}<circle cx="${x(n - 1)}" cy="${y(r.closes[n - 1])}" r="4.5" fill="var(--ink)"/>
    <text x="0" y="${H - 4}" font-size="11" fill="var(--mut)">${esc(r.dates[0])}</text><text x="${cw - 8}" y="${H - 4}" font-size="11" fill="var(--mut)" text-anchor="end">${esc(r.dates[n - 1])} ${esc(num(r.ltp))}</text>`;
};
const bigRO = new ResizeObserver(() => drawBig());
function render() {
  const f = [['all', `All ${rows.length}`], ['hot', `Signals & near ${c.sig + c.vol + c.near}`], ['gain', 'Top gainers'], ['lose', 'Top losers'], ['down', `Downtrend ${c.down}`]];
  $('chips').innerHTML = f.map(([k, l]) => `<button class="chip" type="button" data-f="${k}" aria-pressed="${filter === k}">${esc(l)}</button>`).join('');
  const rank = {sig: 0, vol: 1, near: 2, watch: 3, down: 4};
  let list = rows.slice();
  if (filter === 'hot') list = list.filter(r => ['sig', 'vol', 'near'].includes(r.st));
  if (filter === 'down') list = list.filter(r => r.st === 'down');
  if (filter === 'gain') list.sort((a, b) => b.day - a.day); else if (filter === 'lose') list.sort((a, b) => a.day - b.day);
  else list.sort((a, b) => rank[a.st] - rank[b.st] || a.gap - b.gap);
  if (!list.length) { $('scan').innerHTML = '<div class="empty">No stocks in this group right now.</div>'; return; }
  $('scan').innerHTML = `<table class="stack"><thead><tr><th>Stock</th><th>3 months</th><th class="n">Price</th><th class="n">Today</th><th>Gap to breakout</th><th class="n">Volume</th><th>Status</th></tr></thead><tbody>${list.map(r => {
    const [lbl, cls] = STATUS[r.st];
    const g = r.gap <= 0 ? `<div class="gap"><div class="bar"><i style="width:100%;background:var(--up)"></i></div><b class="ok">above</b></div>`
      : `<div class="gap"><div class="bar"><i style="width:${Math.max(4, 100 - Math.min(r.gap, 10) * 10)}%;background:${r.st === 'down' ? 'var(--dn)' : r.st === 'near' ? 'var(--y)' : 'var(--mut)'}"></i></div><b>${r.gap.toFixed(1)}%</b></div>`;
    const op = openSym === r.sym;
    return `<tr class="row" data-sym="${esc(r.sym)}" tabindex="0" aria-expanded="${op}"><td data-l="Stock"><b>${esc(r.sym)}</b></td><td data-l="3 months">${mini(r)}</td><td class="n" data-l="Price">${num(r.ltp)}</td>
      <td class="n ${r.day > 0 ? 'ok' : r.day < 0 ? 'no' : ''}" data-l="Today">${pct(r.day)}</td><td data-l="Gap to breakout">${g}</td><td class="n" data-l="Volume">${r.volx.toFixed(1)}×</td>
      <td data-l="Status"><span class="tag ${cls}">${lbl}</span></td></tr>${op ? `<tr class="detail"><td colspan="7">${detail(r)}</td></tr>` : ''}`;
  }).join('')}</tbody></table>`;
  const s = document.getElementById('big'); if (s) { bigRO.disconnect(); bigRO.observe(s); drawBig(); }
}
render();
$('chips').addEventListener('click', e => { const b = e.target.closest('[data-f]'); if (b) { filter = b.dataset.f; render(); } });
const toggle = sym => { openSym = openSym === sym ? null : sym; render(); };
$('scan').addEventListener('click', e => { const t = e.target.closest('tr.row'); if (t) toggle(t.dataset.sym); });
$('scan').addEventListener('keydown', e => { const t = e.target.closest('tr.row'); if (t && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); toggle(t.dataset.sym); } });
}
</script></body></html>"""


def render(data):
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return TEMPLATE.replace("__DATA__", blob)
