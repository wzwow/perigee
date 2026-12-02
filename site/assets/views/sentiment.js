import { load } from "../data.js";
import { esc, fmtDate, num, sgn, cls } from "../ui.js";
import { lineChart } from "../charts.js";
import { srcLine, gauge, wallsCard, wireWalls } from "./shared.js";

export async function render(main) {
  const s = await load("sentiment");
  const pc = s.putcall || {}, g = s.gpr, v = s.vix, W = s.walls || {};
  const NA = (what) => `<div class="unavail"><h3>Not available this run</h3><p>${what} — a source failed to refresh or has no data. Nothing is estimated in its place.</p></div>`;
  main.innerHTML = `
  <section aria-labelledby="t"><p class="eyebrow">Sentiment</p><h1 id="t">What the crowd is doing</h1>
    <p class="lede">Options put/call, volatility and geopolitical risk from free sources — plus a clear list of what we can’t show.</p></section>

  <section class="sec" aria-labelledby="pcs">
    <div class="sec-h"><div><h2 id="pcs">Cboe put/call ratios</h2><p>Daily put/call ratios from Cboe. Only the latest reading and its 3-year percentile are shown; the raw history is not republished. Contrarian reading: a high percentile means options traders are unusually defensive.</p></div></div>
    ${Object.keys(pc).length ? "" : NA("Cboe put/call")}
    <div class="grid gauto" style="grid-template-columns:repeat(auto-fill,minmax(210px,1fr))">${Object.values(pc).map((p) => `<div class="card flat"><span class="tag">${esc(p.label)}</span>
      <div class="pc-big">${num(p.latest, 2)}</div><div class="small muted">10-day avg <b class="num">${num(p.mean10, 2)}</b></div>${gauge(p.pct3y, "calm", "fearful")}
      <div class="small muted">as of ${fmtDate(p.latest_date)}</div></div>`).join("")}</div>
    <div class="grid g2" style="margin-top:16px"><div class="card" id="pcc"></div><div class="card" id="vixc"></div></div>
  </section>

  <section class="sec" aria-labelledby="gp">
    <div class="sec-h"><div><h2 id="gp">Geopolitical risk</h2><p>Caldara–Iacoviello index of newspaper coverage of geopolitical tension. ${g ? `Latest 30-day average <b class="num">${num(g.latest_ma30, 0)}</b> (${num(g.pct3y, 0)}th percentile of three years); latest daily value ${num(g.latest_daily, 0)}; monthly index ${num(g.monthly_latest, 0)} for ${esc(g.monthly_latest_date)}.` : "Currently unavailable."}</p></div></div>
    <div class="card" id="gprc"></div>
  </section>

  <section class="sec" aria-labelledby="wl">
    <div class="sec-h"><div><h2 id="wl">Put/call walls — GLD, SPY, QQQ</h2><p>Strikes where open interest piles up can act as price magnets or barriers. <b>This is a dated snapshot of open interest (${fmtDate((Object.values(W).find((x) => x.snapshot_date) || {}).snapshot_date)}), not a live feed</b>, and only the nearest few expiries are held. Only the top strikes are shown; the full chain isn’t republished.</p></div></div>
    <div class="grid g3">${["GLD", "SPY", "QQQ"].map((t) => wallsCard(t, W[t], { GLD: "Gold ETF (GLD)", SPY: "S&P 500 ETF (SPY)", QQQ: "Nasdaq-100 ETF (QQQ)" }[t])).join("")}</div>
  </section>

  <section class="sec" aria-labelledby="na">
    <div class="sec-h"><div><h2 id="na">Not available</h2><p>Shown here so gaps are visible, not hidden. Scores simply drop these inputs and reweight.</p></div></div>
    <div class="grid g3">
      <div class="unavail"><h3>Retail positioning</h3><p>Retail long/short sentiment for FX and gold is <b>unavailable</b>. The free sources (Myfxbook, IG, OANDA, Dukascopy) need the owner’s login or an API key, so nothing is wired and nothing is estimated. It carries a nominal 10% weight in FX and metal scores and is dropped and reweighted.</p></div>
      <div class="unavail"><h3>AAII investor survey</h3><p><b>Not republished.</b> AAII’s survey data is members’ content. It is used privately as one small input to the index sentiment score, but no readings, history or chart are published here.</p></div>
      <div class="unavail"><h3>Net options flow</h3><p><b>Unavailable.</b> Signed trade-level flow needs a paid options-data feed. Open-interest walls above are the free substitute — they show where contracts sit, not who is buying.</p></div>
    </div>
  </section>`;

  const e = pc.equity, t = pc.total;
  const gate = (sel, ok, what, fn) => { const el = main.querySelector(sel); if (!ok) { el.innerHTML = NA(what); return; } try { fn(el); } catch (err) { console.warn(err); el.innerHTML = NA(what); } };
  gate("#pcc", e && t, "Put/call percentile history", (el) => lineChart(el, { title: "Put/call — 3-year percentile of the 10-day average", sub: "Derived percentile history only. 100 = most defensive in 3 years.", series: [{ name: "Equity", color: "#c79bff", d: e.pct_hist.d, v: e.pct_hist.v }, { name: "Total", color: "#e9c46a", d: t.pct_hist.d, v: t.pct_hist.v }], yMin: 0, yMax: 100, fmt: (x) => num(x, 0), defaultRange: "5Y", source: srcLine(e.meta, "derived percentile; raw ratios not republished") }));
  gate("#vixc", v, "VIX", (el) => lineChart(el, { title: "VIX", sub: `Latest ${num(v.latest, 2)} on ${fmtDate(v.latest_date)}. ${v.note}.`, series: [{ name: "VIX close", color: "#8fb4ff", d: v.d, v: v.v }], fmt: (x) => num(x, 1), defaultRange: "5Y", source: srcLine(v.meta) }));
  gate("#gprc", g, "Geopolitical risk", (el) => lineChart(el, { title: "Geopolitical risk index (daily, 30-day average)", series: [{ name: "GPR 30d avg", color: "#f58ac0", d: g.d, v: g.v }], fmt: (x) => num(x, 0), defaultRange: "5Y", source: srcLine(g.meta) + " · " + esc(g.cite) }));
  wireWalls(main, W);
  return "Sentiment";
}
