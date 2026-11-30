// NSE AutoTrader · iPhone home-screen widget (for the free "Scriptable" app)
// Shows NIFTY 50 and both paper bots' live P&L. Large widget also lists every position.
// Positions come from your private GitHub repo; live prices from Yahoo Finance (may lag a few minutes).

const REPO = "Kaushal270102/nse-autotrader";
const KEY = "nse_autotrader_github_token";

// ---------- GitHub token (asked once, stored in the iPhone keychain) ----------
async function token() {
  if (Keychain.contains(KEY)) return Keychain.get(KEY);
  if (config.runsInWidget) return null;
  const a = new Alert();
  a.title = "GitHub token";
  a.message = "Paste the read-only GitHub token for the nse-autotrader repo. It's saved only on this iPhone.";
  a.addSecureTextField("github_pat_...");
  a.addAction("Save");
  a.addCancelAction("Cancel");
  if ((await a.present()) === -1) return null;
  const t = a.textFieldValue(0).trim();
  if (t) Keychain.set(KEY, t);
  return t || null;
}

async function getStatus(t) {
  const r = new Request(`https://api.github.com/repos/${REPO}/contents/docs/status.json?ref=main`);
  r.headers = { Authorization: `Bearer ${t}`, Accept: "application/vnd.github.raw+json", "User-Agent": "Scriptable" };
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
const inr = v => (v < 0 ? "−₹" : "₹") + Math.abs(Math.round(v)).toLocaleString("en-IN");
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
  t.minimumScaleFactor = 0.7;
  return t;
}

// ---------- build ----------
async function build() {
  const w = new ListWidget();
  w.backgroundColor = C.bg;
  w.setPadding(12, 14, 12, 14);
  w.url = `https://github.com/${REPO}/blob/main/DASHBOARD.md`;
  w.refreshAfterDate = new Date(Date.now() + 15 * 60 * 1000);
  const fam = config.widgetFamily || "large";

  const t = await token();
  if (!t) { text(w, "Open Scriptable and run this script once to add your GitHub token.", 13); return w; }

  let st;
  try { st = await getStatus(t); }
  catch (e) { text(w, "Couldn't read GitHub: " + e.message, 12, "regular", C.dn); text(w, "Check the token is valid.", 11, "regular", C.mut); return w; }

  const syms = [...new Set(st.bots.flatMap(b => b.positions.map(p => p.sym)))];
  const px = {};
  await Promise.all(["^NSEI", ...syms.map(s => s + ".NS")].map(async s => { try { px[s] = await quote(s); } catch (e) {} }));

  // header: NIFTY
  const h = w.addStack(); h.centerAlignContent();
  const nf = px["^NSEI"];
  const hs = h.addStack(); hs.backgroundColor = C.y; hs.cornerRadius = 6; hs.setPadding(2, 6, 2, 6);
  text(hs, "NIFTY", 11, "bold", new Color("#101418"));
  h.addSpacer(6);
  if (nf) {
    const ch = (nf.price - nf.prev) / nf.prev * 100;
    text(h, nf.price.toLocaleString("en-IN", { maximumFractionDigits: 0 }), 14, "bold");
    h.addSpacer(4);
    text(h, `${ch >= 0 ? "+" : "−"}${Math.abs(ch).toFixed(2)}%`, 12, "semi", col(ch));
  } else text(h, "price n/a", 12, "regular", C.mut);
  w.addSpacer(8);

  // each bot
  for (const b of st.bots) {
    let live = 0, inv = 0, missing = false;
    for (const p of b.positions) {
      const q = px[p.sym + ".NS"];
      inv += p.entry * p.qty;
      if (!q) { missing = true; continue; }
      live += (q.price - p.entry) * p.qty - st.pct / 100 * p.entry * p.qty - st.flat;
    }
    const total = b.booked + live;
    const row = w.addStack(); row.centerAlignContent();
    text(row, fam === "small" ? b.name.replace(" bot", "") : b.name, 13, "semi");
    row.addSpacer();
    text(row, inr(total) + (missing ? "*" : ""), fam === "small" ? 15 : 17, "bold", col(total));
    const sub = w.addStack();
    text(sub, `${b.positions.length}/3 stocks · invested ${inr(inv)}`, 11, "regular", C.mut);
    if (fam === "large") {
      for (const p of b.positions) {
        const q = px[p.sym + ".NS"]; const r = w.addStack(); r.setPadding(2, 8, 0, 0);
        const pl = q ? (q.price - p.entry) * p.qty - st.pct / 100 * p.entry * p.qty - st.flat : null;
        text(r, `${p.sym} ×${p.qty}`, 12, "semi"); r.addSpacer();
        text(r, q ? `${q.price.toFixed(2)}  ${inr(pl)}` : "–", 12, "regular", pl == null ? C.mut : col(pl));
        const r2 = w.addStack(); r2.setPadding(0, 8, 0, 0);
        text(r2, `stop ${p.stop}  ·  target ${p.target}`, 10, "regular", C.mut);
      }
    }
    w.addSpacer(6);
  }

  w.addSpacer();
  const f = w.addStack();
  const now = new Date(); const df = new DateFormatter(); df.dateFormat = "HH:mm";
  text(f, `Prices ${df.string(now)} · bots ran ${st.bots.map(b => b.last_run.split(" ").pop()).join(" / ")}`, 9, "regular", C.mut);
  return w;
}

const widget = await build();
if (config.runsInWidget) Script.setWidget(widget);
else await widget.presentLarge();
Script.complete();
