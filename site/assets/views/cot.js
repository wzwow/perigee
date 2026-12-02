import { load } from "../data.js";
import { esc, fmtDate, num, sgn, cls } from "../ui.js";
import { lineChart } from "../charts.js";
import { srcLine } from "./shared.js";

const MK = [
  ["EUR", "Euro (EUR)", "fx"], ["GBP", "British pound (GBP)", "fx"], ["JPY", "Japanese yen (JPY)", "fx"], ["CHF", "Swiss franc (CHF)", "fx"], ["CAD", "Canadian dollar (CAD)", "fx"],
  ["AUD", "Australian dollar (AUD)", "fx"], ["NZD", "New Zealand dollar (NZD)", "fx"], ["USD_INDEX", "US dollar index", "fx"],
  ["GOLD", "Gold", "com"], ["SILVER", "Silver", "com"], ["WTI", "WTI crude oil", "com"],
  ["SP500", "S&P 500 (E-mini)", "idx"], ["NASDAQ100", "Nasdaq-100 (E-mini)", "idx"], ["DOW", "Dow Jones (×$5)", "idx"], ["UST10Y", "10Y Treasury note", "rate"],
];
const GR = [["all", "All"], ["fx", "Currencies"], ["com", "Metals & energy"], ["idx", "Indices"], ["rate", "Rates"]];
const lastNN = (a) => { for (let i = a.length - 1; i >= 0; i--) if (a[i] != null) return a[i]; return null; };

export async function render(main) {
  const cot = await load("cot");
  const rows = MK.map(([k, name, g]) => {
    const c = cot[k]; if (!c || !c.d?.length) return { k, name, g, miss: true };
    const n = c.d.length, v = c.net_pct_oi;
    return { k, name, g, c, d: c.d[n - 1], pct: lastNN(c.pct3y), net: v[n - 1], netc: c.net[n - 1], oi: c.oi[n - 1], w1: n > 1 ? v[n - 1] - v[n - 2] : null, w4: n > 4 ? v[n - 1] - v[n - 5] : null, mm: c.mm_net ? c.mm_net[n - 1] : null };
  });
  const st = { g: "all", key: "pct", dir: -1, sel: (rows.find((r) => !r.miss) || {}).k };
  main.innerHTML = `
  <section aria-labelledby="t"><p class="eyebrow">COT · weekly positioning</p><h1 id="t">What large speculators are holding</h1>
    <p class="lede">The CFTC’s Commitments of Traders report, futures-only, for the markets behind our scores. Net position = non-commercial longs minus shorts, shown as a share of open interest. Reports reflect Tuesday’s positions and appear the following Friday, so they are always a few days old.</p></section>
  <section class="sec" aria-labelledby="mt">
    <div class="sec-h"><div><h2 id="mt">Markets</h2><p>Click a header to sort. The percentile compares today’s net position with its own last three years: above ~95 or below ~5 flags a crowded trade, a warning only, not part of the score. Pick a row to chart it.</p></div></div>
    <div class="toolbar"><div class="seg" id="grp" role="group" aria-label="Filter by market type">${GR.map(([k, l]) => `<button type="button" data-g="${k}" aria-pressed="${k === "all"}">${l}</button>`).join("")}</div></div>
    <div class="card" style="padding:6px 8px"><div class="tscroll" tabindex="0" role="region" aria-label="COT positioning table, scrollable"><table class="tbl" id="ct"></table></div></div>
  </section>
  <section class="sec" aria-labelledby="ch"><div class="sec-h"><div><h2 id="ch">Chart</h2><p id="chsub"></p></div>
    <label class="small muted">Market <select id="mk" aria-label="Chart market">${rows.filter((r) => !r.miss).map((r) => `<option value="${r.k}">${esc(r.name)}</option>`).join("")}</select></label></div>
    <div class="grid g2"><div class="card" id="c1"></div><div class="card" id="c2"></div></div></section>
  <section class="sec"><div class="card flat"><h3 style="margin-bottom:6px">How to read it</h3><p class="note">Non-commercial traders (mostly funds) tend to follow trends, so a persistently large net long usually accompanies a rising market, and the score treats net long as bullish. The risk is crowding: when almost everyone who wants to be long already is, the same positioning can unwind quickly. For the inverted markets (the 10Y Treasury note future moves opposite to the yield), see the note on each market page. Data: CFTC Public Reporting API, public domain.</p></div></section>`;

  const th = (k, l, r = true) => `<th class="${r ? "r" : ""}" aria-sort="${st.key === k ? (st.dir > 0 ? "ascending" : "descending") : "none"}"><button type="button" class="sortb" data-k="${k}">${l}<span aria-hidden="true">${st.key === k ? (st.dir > 0 ? " ▲" : " ▼") : ""}</span></button></th>`;
  const flag = (p) => (p == null ? "" : p >= 95 ? '<span class="chip warn">crowded long</span>' : p <= 5 ? '<span class="chip warn">crowded short</span>' : "");
  const table = () => {
    const rs = rows.filter((r) => st.g === "all" || r.g === st.g).sort((a, b) => {
      if (st.key === "name") return a.name.localeCompare(b.name) * st.dir;
      if (a.miss || b.miss) return a.miss ? 1 : -1;
      const x = a[st.key], y = b[st.key]; if (x == null && y == null) return 0; if (x == null) return 1; if (y == null) return -1; return (x - y) * st.dir;
    });
    document.getElementById("ct").innerHTML = `<thead><tr>${th("name", "Market", false)}${th("net", "Net % of OI")}${th("netc", "Net contracts")}${th("pct", "3y percentile")}${th("w1", "1w Δ")}${th("w4", "4w Δ")}<th>Flag</th>${th("d", "Report date")}<th><span class="sr">Chart</span></th></tr></thead><tbody>${rs.map((r) => r.miss
      ? `<tr><th scope="row" style="text-align:left">${esc(r.name)}</th><td colspan="8" class="muted">Not available this run (CFTC fetch failed); nothing is estimated.</td></tr>`
      : `<tr class="${r.k === st.sel ? "sel" : ""}"><th scope="row" style="text-align:left">${esc(r.name)}</th><td class="r num ${cls(r.net)}">${sgn(r.net, 1)}%</td><td class="r num">${r.netc.toLocaleString("en-GB")}</td>
        <td class="r" style="min-width:130px"><span class="num">${r.pct == null ? "—" : num(r.pct, 0)}</span>${r.pct == null ? "" : `<span class="pbar" role="img" aria-label="${num(r.pct, 0)}th percentile over 3 years"><i style="left:${Math.max(2, Math.min(98, r.pct))}%"></i></span>`}</td><td class="r num ${cls(r.w1)}">${sgn(r.w1, 1)}</td><td class="r num ${cls(r.w4)}">${sgn(r.w4, 1)}</td><td>${flag(r.pct)}</td><td class="num small">${fmtDate(r.d)}</td>
        <td><button type="button" class="btn pick" data-k="${r.k}" aria-label="Chart ${esc(r.name)}">Chart</button></td></tr>`).join("")}</tbody>`;
  };
  const chart = () => {
    const r = rows.find((x) => x.k === st.sel); if (!r || r.miss) { document.getElementById("c1").innerHTML = document.getElementById("c2").innerHTML = '<div class="unavail"><h3>Not available this run</h3></div>'; return; }
    document.getElementById("mk").value = st.sel;
    document.getElementById("chsub").textContent = `${r.name}: report of ${fmtDate(r.d)}, net ${sgn(r.net, 1)}% of open interest, ${r.pct == null ? "percentile n/a" : num(r.pct, 0) + "th percentile of three years"}.`;
    lineChart(document.getElementById("c1"), { title: `${r.name} — net speculative position`, sub: "Non-commercial longs minus shorts, % of open interest.", series: [{ name: "Net % of OI", color: "#e9c46a", d: r.c.d, v: r.c.net_pct_oi, step: true }], zero: true, fmt: (v) => num(v, 1) + "%", yFmt: (v) => v + "%", defaultRange: "5Y", source: srcLine(r.c.meta) });
    lineChart(document.getElementById("c2"), { title: `${r.name} — 3-year percentile`, sub: "0 = most short in three years, 100 = most long.", series: [{ name: "Percentile", color: "#8fb4ff", d: r.c.d, v: r.c.pct3y, step: true }], yMin: 0, yMax: 100, fmt: (v) => num(v, 0), bands: [{ y: 95, label: "crowded long", color: "#e9c46a88" }, { y: 5, label: "crowded short", color: "#e9c46a88" }], defaultRange: "5Y", source: srcLine(r.c.meta) });
  };
  main.querySelector("#ct").addEventListener("click", (e) => {
    const sb = e.target.closest("button.sortb"); if (sb) { if (st.key === sb.dataset.k) st.dir = -st.dir; else { st.key = sb.dataset.k; st.dir = sb.dataset.k === "name" ? 1 : -1; } table(); main.querySelector(`#ct button[data-k="${st.key}"]`)?.focus(); return; }
    const p = e.target.closest("button.pick"); if (p) { st.sel = p.dataset.k; table(); chart(); document.getElementById("ch").scrollIntoView({ behavior: "smooth", block: "start" }); main.querySelector(`#ct button.pick[data-k="${st.sel}"]`)?.focus({ preventScroll: true }); }
  });
  main.querySelector("#grp").addEventListener("click", (e) => { const b = e.target.closest("button"); if (!b) return; st.g = b.dataset.g; main.querySelectorAll("#grp button").forEach((x) => x.setAttribute("aria-pressed", x.dataset.g === st.g)); table(); });
  main.querySelector("#mk").addEventListener("change", (e) => { st.sel = e.target.value; table(); chart(); });
  table(); chart();
  return "COT positioning";
}
