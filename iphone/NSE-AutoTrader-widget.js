// AutoTrader · iPhone home-screen widget (for the free "Scriptable" app)
// Shows India + US: index moves, each paper bot's live P&L, and a combined total in rupees.
// Large size also lists every open position. Tapping the widget opens the overview dashboard.
// Positions come from the public GitHub repo; live prices from Yahoo Finance (may lag a few minutes).

const REPO = "Kaushal270102/nse-autotrader";
const DASHBOARD = "https://kaushal270102.github.io/nse-autotrader/";
const MARKETS = [
  { key: "in", name: "India", file: "docs/status.json", index: "^NSEI", indexName: "NIFTY", suffix: ".NS", cur: "₹" },
  { key: "us", name: "US", file: "docs/us/status.json", index: "^GSPC", indexName: "S&P", suffix: "", cur: "$" },
];

async function getStatus(file) {
  const r = new Request(`https://raw.githubusercontent.com/${REPO}/main/${file}?t=${Date.now()}`);
  const txt = await r.loadString();
  if (r.response.statusCode !== 200) throw new Error(`GitHub ${r.response.statusCode}`);
  return JSON.parse(txt);
}

async function quote(sym) {
  const r = new Request(`https://query1.finance.yahoo.com/v8/finance/chart/${encodeURIComponent(sym)}?interval=1d&range=1d`);
  r.headers = { "User-Agent": "Mozilla/5.0" };
  const j = await r.loadJSON();
  const m = j.chart.result[0].meta;
  return { price: m.regularMarketPrice, prev: m.chartPreviousClose ?? m.previousClose };
}

// ---------- helpers ----------
const money = (v, cur) => {
  const d = cur === "$" ? 2 : 0;
  return (v < 0 ? "−" : "") + cur + Math.abs(v).toLocaleString(cur === "$" ? "en-US" : "en-IN", { minimumFractionDigits: d, maximumFractionDigits: d });
};
const C = {
  bg: Color.dynamic(new Color("#ffffff"), new Color("#101418")),
  ink: Color.dynamic(new Color("#101418"), new Color("#eef1f4")),
  mut: Color.dynamic(new Color("#5b6672"), new Color("#97a2ae")),
  up: Color.dynamic(new Color("#0f8a4f"), new Color("#3ccf86")),
  dn: Color.dynamic(new Color("#c62f2f"), new Color("#ff6b6b")),
  y: new Color("#ffd84a"),
};
const col = v => (v > 0 ? C.up : v < 0 ? C.dn : C.ink);
function text(stack, s, size, weight = "regular", color = C.ink) {
  const t = stack.addText(s);
  t.font = weight === "bold" ? Font.boldSystemFont(size) : weight === "semi" ? Font.semiboldSystemFont(size) : Font.systemFont(size);
  t.textColor = color;
  t.lineLimit = 1;
  t.minimumScaleFactor = 0.6;
  return t;
}

// ---------- build ----------
async function build() {
  const w = new ListWidget();
  w.backgroundColor = C.bg;
  w.setPadding(12, 14, 12, 14);
  w.url = DASHBOARD; // tap opens the overview dashboard
  w.refreshAfterDate = new Date(Date.now() + 15 * 60 * 1000);
  const fam = config.widgetFamily || "large";

  // load both markets
  const data = await Promise.all(MARKETS.map(async m => {
    try { return { ...m, st: await getStatus(m.file) }; } catch (e) { return { ...m, err: e.message }; }
  }));
  const syms = ["^NSEI", "^GSPC", "USDINR=X"];
  for (const d of data) if (d.st) for (const b of d.st.bots) for (const p of b.positions) syms.push(p.sym + d.suffix);
  const px = {};
  await Promise.all([...new Set(syms)].map(async s => { try { px[s] = await quote(s); } catch (e) {} }));
  const fx = px["USDINR=X"] ? px["USDINR=X"].price : 92.3;

  // work out live P&L per bot
  let grand = 0;
  for (const d of data) {
    if (!d.st) continue;
    d.total = 0;
    for (const b of d.st.bots) {
      let live = 0;
      b.rows = [];
      for (const p of b.positions) {
        const q = px[p.sym + d.suffix];
        const pl = q ? (q.price - p.entry) * p.qty - d.st.pct / 100 * p.entry * p.qty - d.st.flat : null;
        if (pl != null) live += pl;
        b.rows.push({ ...p, now: q ? q.price : null, pl });
      }
      b.live = b.booked + live;
      d.total += b.live;
    }
    grand += d.cur === "$" ? d.total * fx : d.total;
  }

  // header: total + indices
  const h = w.addStack(); h.centerAlignContent();
  const tag = h.addStack(); tag.backgroundColor = C.y; tag.cornerRadius = 6; tag.setPadding(2, 6, 2, 6);
  text(tag, "AutoTrader", 11, "bold", new Color("#101418"));
  h.addSpacer();
  text(h, money(grand, "₹"), fam === "small" ? 15 : 18, "bold", col(grand));
  if (fam !== "small") {
    const ix = w.addStack();
    for (const d of data) {
      const q = px[d.index];
      if (!q) continue;
      const ch = (q.price - q.prev) / q.prev * 100;
      text(ix, `${d.indexName} ${q.price.toLocaleString("en-IN", { maximumFractionDigits: 0 })} `, 11, "regular", C.mut);
      text(ix, `${ch >= 0 ? "+" : "−"}${Math.abs(ch).toFixed(2)}%`, 11, "semi", col(ch));
      ix.addSpacer(10);
    }
  }
  w.addSpacer(6);

  // each market
  for (const d of data) {
    const row = w.addStack(); row.centerAlignContent();
    text(row, d.name, 14, "bold");
    row.addSpacer();
    if (d.err) { text(row, "no data", 12, "regular", C.mut); continue; }
    text(row, money(d.total, d.cur) + (d.cur === "$" ? `  ≈${money(d.total * fx, "₹")}` : ""), 14, "bold", col(d.total));
    if (fam === "small") continue;
    for (const b of d.st.bots) {
      const r = w.addStack(); r.setPadding(1, 8, 0, 0);
      text(r, `${b.name.replace(" bot", "")} · ${b.positions.length}/3`, 11, "regular", C.mut);
      r.addSpacer();
      text(r, money(b.live, d.cur), 11, "semi", col(b.live));
      if (fam === "large") {
        for (const p of b.rows) {
          const pr = w.addStack(); pr.setPadding(0, 16, 0, 0);
          text(pr, `${p.sym} ×${+Number(p.qty).toFixed(4)}`, 10, "regular", C.mut);
          pr.addSpacer();
          text(pr, p.now == null ? "–" : `${p.now.toFixed(2)}  ${money(p.pl, d.cur)}`, 10, "regular", p.pl == null ? C.mut : col(p.pl));
        }
      }
    }
    w.addSpacer(5);
  }

  w.addSpacer();
  const df = new DateFormatter(); df.dateFormat = "HH:mm";
  text(w, `Updated ${df.string(new Date())} · paper money · tap for dashboard`, 9, "regular", C.mut);
  return w;
}

const widget = await build();
if (config.runsInWidget) Script.setWidget(widget);
else await widget.presentLarge();
Script.complete();
