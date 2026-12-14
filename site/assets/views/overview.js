import { load } from "../data.js";
import { esc, fmtDate, num, sgn, cls, moon, dbar, biasChip, biasClass, COMP, COMP_SHORT, CLASS, ageDays } from "../ui.js";
import { sparkline } from "../charts.js";
import { goldWidget } from "../calfmt.js";

const MAJORS = ["EURUSD", "GBPUSD", "USDJPY", "USDCHF", "USDCAD", "AUDUSD", "NZDUSD"];
const GROUPS = [
  ["all", "All", () => true], ["maj", "FX majors", (k, a) => MAJORS.includes(k)], ["cross", "FX crosses", (k, a) => a.class === "fx" && !MAJORS.includes(k)],
  ["mat", "Gold, silver & oil", (k, a) => a.class === "metal" || a.class === "oil"], ["idx", "Indices", (k, a) => a.class === "index"], ["yld", "US 10Y", (k, a) => a.class === "yield"],
];
const state = { group: "all", sort: "abs" };

export async function render(main, _arg, { scores: sc }) {
  const [hist, macro, sent, man, cal] = await Promise.all([load("score_history").catch(() => null), load("macro"), load("sentiment"), load("manifest").catch(() => []), load("calendar").catch(() => null)]);
  const bad = man.filter((m) => (m.status === "error" || m.status === "missing") && !/aaii/i.test(m.series_id));
  const RY = macro.spreads?.DFII10, USDX = macro.spreads?.DTWEXBGS, GPR = sent.gpr;
  const A = sc.assets, gold = A.XAUUSD;
  const nm = (k) => A[k].display;
  const goldSpark = hist ? sparkline(hist.assets.XAUUSD.total.slice(-260), { color: "#e9c46a", w: 420, h: 70 }) : "";

  main.innerHTML = `
  <section aria-labelledby="t">
    <p class="eyebrow">Overview · scores as of ${fmtDate(sc.as_of)}</p>
    <h1 id="t">Where the macro tide is pulling</h1>
    <p class="lede">One transparent bias score per market, from −10 to +10, built from positioning, trend, rates, macro momentum and sentiment. Every number carries its source and date. The moon fills as the bias turns bullish.</p>
  </section>

  ${bad.length ? `<p class="chip warn" style="margin-top:16px;white-space:normal" role="status">${bad.length} of ${man.length} data series ${bad.length === 1 ? "is" : "are"} delayed or unavailable in this build (${esc(bad.slice(0, 4).map((m) => m.series_id).join(", "))}${bad.length > 4 ? ", …" : ""}). Affected components are dropped or flagged — see Method › Data freshness.</p>` : ""}
  <div class="hero sec" style="margin-top:26px">
    <article class="card gold-card" aria-labelledby="gt">
      <p class="eyebrow">Featured · Gold (XAUUSD)</p>
      <div class="gold-top">
        ${moon(gold.total, 96)}
        <div class="meta">
          <div class="score-big ${cls(gold.total)}" id="gt" aria-label="Gold score ${sgn(gold.total)}">${sgn(gold.total)}</div>
          <div>${biasChip(gold.bias)}</div>
        </div>
        <div class="meta small muted" style="margin-left:auto;min-width:150px">
          <span>Coverage <b class="num">${Math.round(gold.coverage * 100)}%</b></span>
          <span>Agreement <b class="num">${Math.round(gold.agreement * 100)}%</b></span>
          <span>Price basis: COMEX futures*</span>
        </div>
      </div>
      <div style="margin:14px 0 4px">${Object.entries(gold.components).map(([k, c]) => `
        <div class="crow"><span>${COMP[k]}<br><span class="w">weight ${Math.round(c.effective_weight * 100)}% · ${fmtDate(c.as_of)}</span></span>${dbar(c.score)}<span class="num n ${cls(c.score)}">${sgn(c.score, 1)}</span></div>`).join("")}
        ${gold.missing.map((m) => `<div class="crow"><span>${COMP[m.component] || m.component}<br><span class="w">weight ${Math.round(m.weight * 100)}%</span></span><span class="chip na">unavailable — dropped &amp; reweighted</span><span></span></div>`).join("")}
      </div>
      <div class="grid" style="grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin-top:10px" aria-label="Gold drivers right now">
        ${[RY && ["10Y real yield", num(RY.latest, 2) + "%", RY.latest_date, "FRED"], USDX && ["Broad USD index", num(USDX.latest, 1), USDX.latest_date, "FRED"], GPR && ["Geopolitical risk (30d)", num(GPR.latest_ma30, 0), GPR.latest_date, "GPR"]].filter(Boolean).map(([k, v, d, s]) => `<div class="card flat" style="padding:10px 12px"><span class="tag">${k}</span><div class="score-md" style="font-size:1.7rem">${v}</div><div class="small muted">${fmtDate(d)} · ${s}</div></div>`).join("")}</div>
      ${goldSpark ? `<div style="margin-top:8px"><div class="legend-note">Gold score, last ~12 months (reconstructed history; zero line dotted)</div>${goldSpark}</div>` : ""}
      <div style="margin-top:12px">${goldWidget(cal)}</div>
      <p style="margin:12px 0 0;display:flex;gap:16px;flex-wrap:wrap;align-items:center"><a class="linkbtn" href="#/asset/XAUUSD">Full gold breakdown, drivers &amp; history →</a><span class="small muted">*futures front-month, not spot — see Method</span></p>
    </article>

    <article class="card" aria-labelledby="ts">
      <div class="sec-h" style="margin-bottom:10px"><div><p class="eyebrow">Top setups</p><h2 id="ts">Strongest, most agreed</h2><p>Ranked by |score| × agreement across components. Needs |score| ≥ 2 and ≥ 60% coverage.</p></div></div>
      <ol class="setups">${sc.top_setups.map((s) => {
        const a = A[s.asset];
        return `<li><a class="setup" href="#/asset/${s.asset}" aria-label="${esc(nm(s.asset))}, ${s.direction.toLowerCase()}, score ${sgn(s.total)}">
          <span class="rk">${String(s.rank).padStart(2, "0")}</span>${moon(s.total, 36)}
          <span><span class="nm">${esc(nm(s.asset))}</span> <span class="chip ${s.direction === "LONG" ? "bull" : "bear"}">${s.direction === "LONG" ? "▲ Long bias" : "▼ Short bias"}</span><br><span class="dr">${s.drivers.map((d) => `${COMP_SHORT[d.component] || d.component} ${sgn(d.score, 1)}`).join(" · ")}</span></span>
          <span class="sc"><span class="num ${cls(s.total)}">${sgn(s.total)}</span><br><span class="dr">agree ${Math.round(s.agreement * 100)}%</span></span></a></li>`;
      }).join("")}</ol>
      <p class="small muted" style="margin:12px 0 0"><a href="#/scanner">Top setups as a table →</a> “Long bias / short bias” describes the score’s direction, not a trade signal.</p>
    </article>
  </div>

  <section class="sec" aria-labelledby="gr">
    <div class="sec-h"><div><h2 id="gr">All markets</h2><p>${Object.keys(A).length} scorecards. Tap a card for the full component breakdown, or <a href="#/scanner">open the sortable table</a>.</p></div></div>
    <div class="toolbar">
      <div class="seg" id="grp" role="group" aria-label="Filter by group"></div>
      <label>Sort <select id="sort"><option value="abs">Strongest bias</option><option value="bull">Most bullish</option><option value="bear">Most bearish</option><option value="name">Name</option></select></label>
      <div class="seg" id="dens" role="group" aria-label="Card density"><button type="button" data-d="roomy" aria-pressed="true">Detailed</button><button type="button" data-d="dense" aria-pressed="false">Dense</button></div>
    </div>
    <div class="grid gauto" id="cards"></div>
  </section>

  <section class="sec" aria-labelledby="cal"><div class="card flat"><h3 id="cal" style="margin-bottom:6px">Economic calendar</h3><p class="note">This week and next, in Singapore time, for the eight currencies we score, with gold-moving US releases highlighted. Forecasts are unverified: the provider doesn’t state where they come from. <a href="#/calendar">Open the calendar →</a> The <a href="#/economy">Economy page</a> charts the realised US data that feeds the macro scores.</p></div></section>`;

  const grp = main.querySelector("#grp"), cards = main.querySelector("#cards"), sortSel = main.querySelector("#sort");
  grp.innerHTML = GROUPS.map(([k, l]) => `<button type="button" data-g="${k}" aria-pressed="${state.group === k}">${l}</button>`).join("");
  sortSel.value = state.sort;
  const draw = () => {
    const f = GROUPS.find((g) => g[0] === state.group)[2];
    let ks = Object.keys(A).filter((k) => f(k, A[k]));
    const t = (k) => (A[k].total ?? 0);
    ks.sort(state.sort === "abs" ? (a, b) => Math.abs(t(b)) - Math.abs(t(a)) : state.sort === "bull" ? (a, b) => t(b) - t(a) : state.sort === "bear" ? (a, b) => t(a) - t(b) : (a, b) => nm(a).localeCompare(nm(b)));
    cards.innerHTML = ks.map((k) => card(k, A[k])).join("");
  };
  main.querySelector("#dens").addEventListener("click", (e) => { const b = e.target.closest("button"); if (!b) return; cards.classList.toggle("dense", b.dataset.d === "dense"); main.querySelectorAll("#dens button").forEach((x) => x.setAttribute("aria-pressed", x === b)); });
  grp.addEventListener("click", (e) => { const b = e.target.closest("button"); if (!b) return; state.group = b.dataset.g; grp.querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", x.dataset.g === state.group)); draw(); });
  sortSel.addEventListener("change", () => { state.sort = sortSel.value; draw(); });
  draw();
  return "Overview";
}

function card(k, a) {
  const insuff = /Insufficient/.test(a.bias);
  const comps = Object.entries(a.components);
  const oldest = Math.max(0, ...comps.map(([, c]) => c.age_days || 0));
  return `<a class="card sc-card" href="#/asset/${k}" aria-label="${esc(a.display)}, score ${sgn(a.total)}, ${esc(a.bias)}">
    <div class="sc-head">${moon(a.total, 38)}<div><div class="nm">${esc(a.display)}</div><div class="cl">${esc(CLASS[a.class] || a.class)}${k !== a.display ? " · " + esc(k) : ""}</div></div>
      <div class="sc-score"><span class="score-md ${cls(a.total)}">${insuff ? "n/a" : sgn(a.total, 1)}</span></div></div>
    <div>${biasChip(a.bias)}</div>
    <div class="minibars">${comps.map(([c, v]) => `<div class="mb${v.reference_only ? " ref" : ""}"${v.reference_only ? ' title="Weight 0% in v1.1: shown for reference, does not move the total"' : ""}><span>${COMP_SHORT[c]}</span>${dbar(v.score)}</div>`).join("")}
      ${a.missing.length ? `<div class="mb"><span>missing</span><span>${a.missing.map((m) => COMP_SHORT[m.component] || m.component).join(", ")}</span></div>` : ""}</div>
    <div class="sc-foot"><span>cov ${Math.round(a.coverage * 100)}% · agree ${Math.round(a.agreement * 100)}%</span><span title="Age of the oldest input in this score">oldest input ${oldest}d</span></div></a>`;
}
