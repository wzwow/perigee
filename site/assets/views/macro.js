import { load } from "../data.js";
import { esc, fmtDate, num, sgn, cls, dbar, big } from "../ui.js";
import { lineChart } from "../charts.js";
import { srcLine, gauge } from "./shared.js";

const zCol = (z, a = 0.5) => (z == null ? "transparent" : z >= 0 ? `rgba(98,214,180,${(0.1 + a * Math.min(1, z / 2.5)).toFixed(2)})` : `rgba(255,143,126,${(0.1 + a * Math.min(1, -z / 2.5)).toFixed(2)})`);
const KINDS = [["jobs", "Jobs", "unemployment rate"], ["inflation", "Inflation", "consumer prices"], ["growth", "Growth", "real GDP"]];
const COL = { USD: "#e9c46a", EUR: "#8fb4ff", GBP: "#c79bff", JPY: "#f58ac0", CAD: "#62d6b4", CHF: "#ff9f6b", AUD: "#7fd6e8", NZD: "#aab0c4" };
const P8 = { USD: "#e9c46a", EUR: "#8fb4ff", GBP: "#c79bff", JPY: "#f58ac0", CHF: "#ff9f6b", CAD: "#62d6b4", AUD: "#7fd6e8", NZD: "#aab0c4" };

export async function render(main, _a, { scores: sc }) {
  const m = await load("macro");
  m.strength = m.strength || {}; m.policy = m.policy || {}; m.spreads = m.spreads || {}; m.credit = m.credit || {};
  main.innerHTML = `
  <section aria-labelledby="t"><p class="eyebrow">Macro</p><h1 id="t">The economic backdrop</h1>
    <p class="lede">Jobs, inflation and growth across the major economies where free data exists, our own momentum index, carry, and the market spreads that gold and FX watch.</p></section>

  <section class="sec" aria-labelledby="hm">
    <div class="sec-h"><div><h2 id="hm">Country heatmap</h2><p>Latest reading per indicator, with the recent run as a strip (oldest → newest). Colour = momentum versus the country’s own history: <b class="pos">green</b> = jobs improving / inflation accelerating / growth above norm, <b class="neg">red</b> = the opposite. Hatched = no fresh free series.</p></div></div>
    <div class="card"><div class="tscroll" tabindex="0" role="region" aria-label="Country macro heatmap, scrollable"><table class="heat"><thead><tr><th scope="col"></th>${KINDS.map((k) => `<th scope="col">${k[1]}</th>`).join("")}</tr></thead>
      <tbody>${Object.entries(m.heat).map(([c, r]) => `<tr><th scope="row" class="cty" style="color:var(--ink)">${esc(r.name)}</th>${KINDS.map(([k]) => cell(r.name, k, r[k])).join("")}</tr>`).join("")}</tbody></table></div>
      <div class="hlegend" style="margin-top:12px"><span>weaker</span><span class="ramp" aria-hidden="true">${[-2.5, -1.7, -0.8, 0, 0.8, 1.7, 2.5].map((z) => `<i style="background:${zCol(z, 0.8)}"></i>`).join("")}</span><span>stronger</span><span class="muted">· z-score of change vs own 10-year history (GDP: quarterly level vs own history)</span></div>
      <p class="small muted" style="margin:10px 0 0">Gaps: Japan’s and Switzerland’s inflation series in the free OECD feed are out of date, so those cells stay empty. Missing cells are never estimated. Germany/France/Italy/euro area: Eurostat. UK: ONS. US: FRED. Japan, Canada, Australia, New Zealand, Switzerland: OECD. Hover or focus a cell for its source.</p></div>
  </section>

  <section class="sec" aria-labelledby="mi">
    <div class="sec-h"><div><h2 id="mi">Perigee momentum index</h2><p>Our own composite of jobs, inflation (hawkish = positive) and growth momentum per country. It is <b>not</b> Citi’s surprise index or any published index — it measures momentum versus history, not versus forecasts.</p></div></div>
    <div class="grid g2"><div class="card" id="mchart"></div><div class="card"><h3 style="margin-bottom:10px">Latest reading</h3>${strengthTable(m.strength)}</div></div>
  </section>

  <section class="sec" aria-labelledby="cs">
    <div class="sec-h"><div><h2 id="cs">Policy-rate &amp; carry scanner</h2><p>Central-bank policy rates (BIS) and the rate gap for every FX pair we score. Positive gap = the base currency pays more, so a long position earns carry (before FX moves and costs).</p></div></div>
    <div class="grid g2"><div class="card"><h3 style="margin-bottom:10px">Policy rates</h3>${Object.keys(m.policy).length ? rateTable(m.policy) : `<p class="muted">Not available this run.</p>`}</div><div class="card" id="pchart"></div></div>
    <div class="card" style="margin-top:16px"><h3 style="margin-bottom:6px">Pair carry scanner</h3><p class="note" style="margin-bottom:10px">Click a header to sort. Rates score is the −10…+10 component used in each pair’s total (gap level 70%, 6-month change 30%).</p><div id="carry"></div></div>
  </section>

  <section class="sec" aria-labelledby="sp">
    <div class="sec-h"><div><h2 id="sp">Market spreads</h2><p>Yield-curve, real-yield, breakeven, credit and dollar readings. US data from FRED.</p></div></div>
    <div class="grid gauto" style="grid-template-columns:repeat(auto-fill,minmax(210px,1fr))" id="kp"></div>
    <div class="grid g2" style="margin-top:16px" id="spc"></div>
  </section>

  <section class="sec" aria-labelledby="na">
    <div class="sec-h"><div><h2 id="na">Not available</h2><p>Shown so the gaps are visible, not hidden. Nothing here is estimated or faked.</p></div></div>
    <div class="grid g3">
      <div class="unavail"><h3>Economic surprise index</h3><p><b>Unavailable.</b> A true surprise index compares each release with the consensus forecast, and consensus data is licensed. The momentum index above is the free substitute: it compares releases with their own history, not with expectations.</p></div>
      <div class="unavail"><h3>Economic calendar</h3><p><b>Unavailable.</b> Release schedules with forecast and previous values come from paid or login-only feeds. The <a href="#/economy">Economy</a> page shows the realised history of the main US releases instead.</p></div>
      <div class="unavail"><h3>2-year yield spreads outside the US</h3><p><b>Unavailable.</b> Free, daily 2-year government yields exist for the US only. Other pairs use central-bank policy-rate gaps (see carry above).</p></div>
    </div>
  </section>`;

  const tryChart = (sel, mk) => { const el = main.querySelector(sel); try { lineChart(el, mk()); } catch (e) { console.warn("panel unavailable", e); el.innerHTML = `<div class="unavail"><h3>Not available this run</h3><p>The sources behind this chart are missing or failed to refresh; nothing is estimated in its place.</p></div>`; } };
  tryChart("#mchart", () => ( { title: "Macro momentum by currency", series: Object.entries(m.strength).map(([c, s]) => ({ name: `${c}${s.n_sub < 3 ? "*" : ""}`, color: COL[c], d: s.d, v: s.macro })), fmt: (v) => sgn(v, 1), zero: true, defaultRange: "5Y", yMin: -10, yMax: 10,
    sub: "Monthly. * = fewer than three sub-indices available (e.g. Japan and Switzerland lack fresh inflation).", source: "Computed by Perigee from Eurostat, ONS and FRED/OECD series. Latest observation per country shown at right." }));
  tryChart("#pchart", () => ( { title: "Policy rates since 2018", series: Object.entries(m.policy).map(([c, s]) => ({ name: c, color: P8[c], d: s.d, v: s.v, step: true })), fmt: (v) => num(v, 2) + "%", yFmt: (v) => v + "%", defaultRange: "5Y", source: srcLine(Object.values(m.policy)[0].meta, "BIS dataset, all currencies") }));
  carry(main.querySelector("#carry"), sc, m);

  // spreads
  const S = m.spreads, kp = main.querySelector("#kp");
  const kcard = (s, d = 2) => `<div class="card flat"><span class="tag">${esc(s.label)}</span><div class="pc-big mono" style="font-family:var(--serif)">${num(s.latest, d)}<small class="muted" style="font-size:.9rem"> ${esc(s.unit)}</small></div><div class="small muted">as of ${fmtDate(s.latest_date)}</div></div>`;
  kp.innerHTML = ["T10Y2Y", "T10Y3M", "DFII10", "T10YIE"].filter((k) => S[k]).map((k) => kcard(S[k])).join("") + Object.values(m.credit).map((c) => `<div class="card flat"><span class="tag">${esc(c.label)}</span><div class="pc-big" style="font-family:var(--serif)">${num(c.latest, 2)}<small class="muted" style="font-size:.9rem"> %</small></div>${gauge(c.pct_3y, "tight", "wide")}<div class="small muted">as of ${fmtDate(c.latest_date)} · ICE BofA via FRED; latest + percentile only (licence)</div></div>`).join("");
  const spc = main.querySelector("#spc"), add = (mk) => { const d = document.createElement("div"); d.className = "card"; spc.appendChild(d); try { lineChart(d, mk()); } catch (e) { console.warn("panel unavailable", e); d.innerHTML = `<div class="unavail"><h3>Not available this run</h3><p>A source behind this chart is missing or failed to refresh; nothing is estimated in its place.</p></div>`; } };
  add(() => ({ title: "Yield-curve spreads", sub: "Below zero = inverted curve.", series: [S.T10Y2Y, S.T10Y3M].map((s, i) => ({ name: s.label, color: ["#e9c46a", "#8fb4ff"][i], d: s.d, v: s.v })), zero: true, fmt: (v) => sgn(v, 2) + " pp", defaultRange: "5Y", source: srcLine(S.T10Y2Y.meta) }));
  add(() => ({ title: "Real yield vs breakeven inflation (10Y)", sub: "Nominal 10Y ≈ real yield + breakeven.", series: [S.DFII10, S.T10YIE].map((s, i) => ({ name: s.label, color: ["#ff9f6b", "#62d6b4"][i], d: s.d, v: s.v })), zero: true, fmt: (v) => num(v, 2) + "%", yFmt: (v) => v + "%", defaultRange: "5Y", source: srcLine(S.DFII10.meta) }));
  add(() => ({ title: "Treasury yields", series: [S.DGS2, S.DGS10].map((s, i) => ({ name: s.label, color: ["#c79bff", "#e9c46a"][i], d: s.d, v: s.v })), fmt: (v) => num(v, 2) + "%", yFmt: (v) => v + "%", defaultRange: "5Y", source: srcLine(S.DGS10.meta) }));
  add(() => ({ title: "US dollar — Fed broad trade-weighted index", series: [{ name: "Broad USD", color: "#7fd6e8", d: S.DTWEXBGS.d, v: S.DTWEXBGS.v }], fmt: (v) => num(v, 1), defaultRange: "5Y", source: srcLine(S.DTWEXBGS.meta) }));
  return "Macro";
}

function cell(country, kind, c) {
  const label = KINDS.find((k) => k[0] === kind)[1];
  if (!c || c.status === "missing") return `<td><div class="hcell miss-c" role="img" aria-label="${esc(country)} ${label}: not available"><b>Not available</b><span>${esc(c?.reason || "no series")}</span></div></td>`;
  const i = c.v.length - 1, z = c.z[i], zl = c.z.filter((x) => x != null).slice(-1)[0];
  const strip = c.z.slice(-12).map((x, k) => `<i style="background:${x == null ? "#ffffff10" : zCol(x, 0.8)}" title="${c.labels.slice(-12)[k]}: ${num(c.v.slice(-12)[k], 2)}"></i>`).join("");
  return `<td><div class="hcell" tabindex="0" style="background:${zCol(zl)}" aria-label="${esc(country)} ${label}: ${num(c.v[i], 2)} ${esc(c.unit)}, momentum z ${sgn(zl, 1)}, as of ${c.asof}" title="${esc(c.src.source_name)} · ${esc(c.unit)} · fetched ${c.src.fetched_at.slice(0, 10)}">
    <span class="big"><span>${num(c.v[i], 1)}${c.unit.startsWith("%") ? "%" : ""}</span><small>z ${sgn(zl, 1)}</small></span>
    <span class="strip" aria-hidden="true">${strip}</span>
    <span class="asof">${c.asof}${c.status === "delayed" ? " · delayed" : ""} · <a href="${esc(c.src.source_url)}" target="_blank" rel="noopener noreferrer" style="color:inherit">${esc(/Office for National/.test(c.src.source_name) ? "ONS" : c.src.source_name.split(/[ (]/)[0])}</a></span></div></td>`;
}

function strengthTable(S) {
  const last = (a) => { for (let i = a.length - 1; i >= 0; i--) if (a[i] != null) return a[i]; return null; };
  return `<div class="tscroll" tabindex="0" role="region" aria-label="Latest momentum readings"><table class="tbl"><thead><tr><th>Currency</th><th>Index</th><th class="r">Jobs</th><th class="r">Infl.</th><th class="r">Growth</th><th class="r">Subs</th><th title="Period end of the stalest sub-index feeding the latest reading">Oldest input</th></tr></thead><tbody>${Object.entries(S).sort((a, b) => last(b[1].macro) - last(a[1].macro)).map(([c, s]) => {
    const v = last(s.macro); return `<tr><th scope="row" style="text-align:left"><span style="color:${COL[c]}">●</span> ${c}</th><td style="min-width:120px"><div class="num ${cls(v)}">${sgn(v, 1)}</div>${dbar(v)}</td>${["jobs", "inflation", "growth"].map((k) => { const x = last(s[k]); return `<td class="r num ${cls(x)}">${x == null ? '<span class="muted" title="not available">n/a</span>' : sgn(x, 1)}</td>`; }).join("")}<td class="r num">${s.n_sub[s.n_sub.length - 1]}/3</td><td class="small muted">${fmtDate(s.latest_obs)}</td></tr>`;
  }).join("")}</tbody></table></div><p class="small muted" style="margin:10px 0 0">Japan and Switzerland have no fresh free inflation series, so their index uses the other sub-indices. Sub-indices on −10…+10 (4 × z, capped).</p>`;
}

function rateTable(P) {
  return `<div class="tscroll" tabindex="0" role="region" aria-label="Policy rates"><table class="tbl"><thead><tr><th>CCY</th><th class="r">Rate</th><th class="r">12m chg</th><th>As of</th></tr></thead><tbody>${Object.entries(P).sort((a, b) => b[1].latest - a[1].latest).map(([c, p]) => `<tr><th scope="row" style="text-align:left"><span style="color:${P8[c]}">●</span> ${c}</th><td class="r num">${num(p.latest, 2)}%</td><td class="r num ${cls(p.chg_12m)}">${p.chg_12m == null ? "—" : sgn(p.chg_12m, 2)}</td><td class="small muted">${fmtDate(p.latest_date)}</td></tr>`).join("")}</tbody></table></div><div class="src-line">${srcLine(Object.values(P)[0].meta, "BIS central bank policy rates, all currencies")}</div>`;
}

function carry(host, sc, m) {
  const rows = Object.entries(sc.assets).filter(([, a]) => a.class === "fx" && a.components.rates).map(([k, a]) => { const c = a.components.rates, i = c.inputs; return { k, name: a.display, b: i.rate_base, q: i.rate_quote, d: i.diff_pp, ch: i.diff_chg_6m, s: c.score, asof: c.as_of }; });
  let key = "d", dir = -1;
  const draw = () => {
    rows.sort((x, y) => (key === "name" ? x.name.localeCompare(y.name) * dir : (x[key] - y[key]) * dir));
    const th = (k, l, r = true) => `<th class="${r ? "r" : ""}" aria-sort="${key === k ? (dir > 0 ? "ascending" : "descending") : "none"}"><button class="btn" style="padding:2px 8px;border-radius:6px" data-k="${k}">${l}${key === k ? (dir > 0 ? " ↑" : " ↓") : ""}</button></th>`;
    host.innerHTML = `<div class="tscroll" tabindex="0" role="region" aria-label="Pair carry table"><table class="tbl"><thead><tr>${th("name", "Pair", false)}${th("b", "Base %")}${th("q", "Quote %")}${th("d", "Gap (pp)")}${th("ch", "6m Δ gap")}${th("s", "Rates score")}<th>Carry direction</th></tr></thead><tbody>${rows.map((r) => `<tr><th scope="row" style="text-align:left"><a href="#/asset/${r.k}">${esc(r.name)}</a></th><td class="r num">${num(r.b, 2)}</td><td class="r num">${num(r.q, 2)}</td><td class="r num ${cls(r.d)}">${sgn(r.d, 2)}</td><td class="r num ${cls(r.ch)}">${sgn(r.ch, 2)}</td><td class="r num ${cls(r.s)}">${sgn(r.s, 1)}</td><td class="small">${r.d > 0.005 ? "Long earns carry" : r.d < -0.005 ? "Short earns carry" : "Flat"}</td></tr>`).join("")}</tbody></table></div>`;
  };
  host.addEventListener("click", (e) => { const b = e.target.closest("button[data-k]"); if (!b) return; if (key === b.dataset.k) dir = -dir; else { key = b.dataset.k; dir = key === "name" ? 1 : -1; } draw(); });
  draw();
}
