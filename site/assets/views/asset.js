import { load } from "../data.js";
import { goldWidget } from "../calfmt.js";
import { esc, fmtDate, num, sgn, cls, moon, dbar, biasChip, COMP, COMP_COLOR, CLASS } from "../ui.js";
import { lineChart } from "../charts.js";
import { srcLine, wallsCard, wireWalls, gauge, WALL_NAME, WALL_FOR, EXPLAIN } from "./shared.js";

const LBL = {
  net_pct_oi: ["Net speculative position", "% of open interest"], pct_3y: ["3-year percentile", "0–100"], chg_1w: ["1-week change", "pp of OI"], chg_4w: ["4-week change", "pp of OI"],
  level_score: ["Level sub-score", "−10…+10"], momentum_score: ["Momentum sub-score", "−10…+10"], structure_score: ["Moving-average structure", "−10…+10"], mom_t: ["Vol-adjusted momentum", "t-ish"],
  vs_sma50_pct: ["Vs 50-day average", "%"], vs_sma200_pct: ["Vs 200-day average", "%"], rate_base: ["Base policy rate", "%"], rate_quote: ["Quote policy rate", "%"],
  diff_pp: ["Rate differential (base − quote)", "pp"], diff_chg_6m: ["6-month change in differential", "pp"], real_yield: ["10Y TIPS real yield", "%"], pct_5y: ["5-year percentile", "0–100"],
  chg_63d: ["~3-month change", "pp"], change_score: ["Change sub-score", "−10…+10"], gpr_ma30: ["Geopolitical risk (30d avg)", "index"], jobs: ["Jobs momentum", "z×4"], inflation: ["Inflation momentum", "z×4"],
  growth: ["Growth momentum", "z×4"], macro: ["Macro index", "score"], n_sub: ["Sub-indices available", "of 3"], put_call_score: ["Put/call sub-score", "−10…+10"], vix_score: ["VIX sub-score", "−10…+10"],
  "put_call.pc_equity_10d": ["Equity put/call (10d avg)", "ratio"], "put_call.pct_3y": ["Put/call 3y percentile", "0–100"], "put_call.obs": ["Put/call observation", "date"],
  "vix.vix": ["VIX", "level"], "vix.sma20": ["VIX 20-day average", "level"], "vix.obs": ["VIX observation", "date"],
};
const label = (k) => {
  if (LBL[k]) return LBL[k];
  const m = k.match(/^(jobs|inflation|growth|macro|n_sub)_([A-Z]{3})$/);
  if (m) return [`${LBL[m[1]][0]} · ${m[2]}`, LBL[m[1]][1]];
  return [k.replace(/[_.]/g, " "), ""];
};
const fmtV = (k, v) => (typeof v === "string" ? (/^\d{4}-\d\d-\d\d$/.test(v) ? fmtDate(v) : esc(v)) : /^n_sub|obs$/.test(k) ? num(v, 0) : num(v, Math.abs(v) >= 100 ? 1 : 2));

const CCY_COT = { EUR: "EUR", GBP: "GBP", JPY: "JPY", CHF: "CHF", CAD: "CAD", AUD: "AUD", NZD: "NZD", USD: "USD_INDEX" };
const COT_NAME = { USD_INDEX: "USD index", GOLD: "Gold futures", SILVER: "Silver futures", WTI: "WTI futures", SP500: "S&P 500 futures", NASDAQ100: "Nasdaq-100 futures", DOW: "Dow futures", UST10Y: "10Y T-note futures (inverted for US10Y)" };
const cotName = (k) => COT_NAME[k] || `${k} futures`;
const COT_COLORS = ["#e9c46a", "#8fb4ff"];

const TABS = [["breakdown", "Breakdown"], ["history", "Score history"], ["positioning", "Positioning (COT)"], ["drivers", "Drivers"], ["evidence", "Evidence"]];

export async function render(main, key, { scores: sc, meta, sub }) {
  const a = sc.assets[key];
  if (!a) { main.innerHTML = `<p class="crumbs"><a href="#/">← Overview</a></p><h1>Unknown asset</h1><p class="muted">No scorecard called “${esc(key)}”.</p>`; return "Not found"; }
  const name = a.display;
  const [cot, hist, macro, sent, cal] = await Promise.all([load("cot"), load("score_history"), load("macro"), load("sentiment"), key === "XAUUSD" ? load("calendar").catch(() => null) : null]);
  const comps = Object.entries(a.components);

  main.innerHTML = `
  <p class="crumbs"><a href="#/">← Overview</a></p>
  <section class="card ${key === "XAUUSD" ? "gold-card" : ""}" aria-labelledby="t">
    <div class="asset-head">${moon(a.total, 88)}
      <div class="grow"><p class="eyebrow">${esc(CLASS[a.class] || a.class)} · ${esc(key)}</p><h1 id="t">${esc(name)}</h1>
        <p class="muted small" style="margin:6px 0 0">${esc(a.long_name !== name ? a.long_name : "")}</p></div>
      <div style="text-align:right"><div class="score-big ${cls(a.total)}" aria-label="score ${sgn(a.total)}">${sgn(a.total)}</div><div>${biasChip(a.bias)}</div></div></div>
    <div class="stats">
      <div class="stat"><span class="k">Scores as of</span><span class="v">${fmtDate(sc.as_of)}</span></div>
      <div class="stat"><span class="k">Coverage</span><span class="v">${Math.round(a.coverage * 100)}%</span></div>
      <div class="stat"><span class="k">Agreement</span><span class="v">${Math.round(a.agreement * 100)}%</span></div>
      <div class="stat"><span class="k">Components</span><span class="v">${comps.length} of ${comps.length + a.missing.length}</span></div>
    </div>
    <div style="margin-top:14px">${dbar(a.total, true)}</div>
    <div class="gauge-l" style="margin-top:4px"><span>−10 bearish</span><span>0</span><span>+10 bullish</span></div>
    <div class="flags">${a.flags.map((f) => `<span class="chip ${/terms_risk|derived/.test(f) ? "warn" : "gold"}">${esc(f.replace(/^uses_terms_risk_source\(.*?\):\s*/, "Derived-only inputs: "))}</span>`).join("")}</div>
  </section>
  ${key === "XAUUSD" ? `<div style="margin-top:14px">${goldWidget(cal)}</div>` : ""}

  <div class="tabs" role="tablist" aria-label="Asset sections">${TABS.map(([id, l]) => `<button type="button" role="tab" id="tab-${id}" data-tab="${id}" aria-controls="panel-${id}" aria-selected="false" tabindex="-1">${l}</button>`).join("")}</div>

  <section class="tabpanel" role="tabpanel" id="panel-breakdown" aria-labelledby="tab-breakdown" hidden>
    <div class="sec-h"><div><h2 id="cb">Component breakdown</h2><p>Each component is scored −10…+10. The total is the weighted mean of those available, with weights renormalised. Weight shown is the share of the total. Open “How this is scored” on any card for the plain-language recipe.</p></div></div>
    <div class="grid g2">${comps.map(([k, c]) => compCard(k, c, sc.as_of)).join("")}
      ${a.missing.map((m) => `<div class="miss"><b>${esc(COMP[m.component] || m.component)}</b><span class="chip na">unavailable</span><span>nominal weight ${Math.round(m.weight * 100)}% dropped and reweighted — ${esc(m.reason)}</span></div>`).join("")}</div>
  </section>

  <section class="tabpanel" role="tabpanel" id="panel-history" aria-labelledby="tab-history" hidden>
    <div class="sec-h"><div><h2 id="hh">Score history</h2><p>${esc(hist.note)}</p></div></div>
    <div class="card" id="histChart"></div>
  </section>

  <section class="tabpanel" role="tabpanel" id="panel-positioning" aria-labelledby="tab-positioning" hidden>
    <div class="sec-h"><div><h2 id="pp">Positioning (COT)</h2><p>What large speculators hold in the futures market, from the weekly CFTC report. <a href="#/cot">Open the full COT page →</a></p></div></div>
    <div class="grid g2" id="cotp"></div>
  </section>

  <section class="tabpanel" role="tabpanel" id="panel-drivers" aria-labelledby="tab-drivers" hidden>
    <div class="sec-h"><div><h2 id="dr">Drivers</h2><p>The raw inputs behind this asset’s score, where we hold publishable data.</p></div></div><div class="grid g2" id="drivers"></div>
  </section>

  <section class="tabpanel" role="tabpanel" id="panel-evidence" aria-labelledby="tab-evidence" hidden>
    <div class="sec-h"><div><h2 id="ev">Evidence</h2><p>How this score has lined up with what the price did next, in the reconstructed history. A description, not a forecast. <a href="#/evidence">Method and pooled results →</a></p></div></div>
    <div id="evid"></div>
  </section>`;

  const build = {};
  build.history = () => {
  const H = hist.assets[key];
  const series = [{ name: "Total", color: "#efe9d6", d: hist.dates, v: H.total, width: 2.6 }].concat(
    Object.keys(H.components).filter((c) => H.components[c].some((x) => x != null)).map((c) => ({ name: COMP[c], color: COMP_COLOR[c], d: hist.dates, v: H.components[c], width: 1.4 })));
  lineChart(main.querySelector("#histChart"), { title: `${name} — total score and components`, sub: "Tick a component to overlay it. Dashed lines mark the ±2 and ±5 bias thresholds.", series, toggle: true, hiddenInit: series.map((_, i) => i).filter((i) => i > 0),
    fmt: (v) => sgn(v, 2), yMin: -10, yMax: 10, zero: true, height: 320, defaultRange: "3Y", bands: [{ y: 5, label: "Strong bullish", color: "#62d6b488" }, { y: 2, label: "Bullish", color: "#62d6b455" }, { y: -2, label: "Bearish", color: "#ff8f7e55" }, { y: -5, label: "Strong bearish", color: "#ff8f7e88" }],
    ariaLabel: `Score history for ${name}`, source: `Computed by Perigee (method v${sc.method_version}) · reconstructed from ${fmtDate(hist.dates[0])}; the live, un-hindsighted log starts at the first scheduled run.` });

  };

  // drivers + positioning
  const dv = main.querySelector("#drivers"), cp = main.querySelector("#cotp"), panels = [];
  const add = (fn) => panels.push(fn);
  const unavail = (d, why) => { d.innerHTML = `<div class="unavail"><h3>Not available this run</h3><p>${esc(why || "A source behind this chart is missing or failed to refresh; nothing is estimated in its place.")}</p></div>`; };
  const chartCard = (build, host = dv) => { const d = document.createElement("div"); d.className = "card"; host.appendChild(d); try { build(d); } catch (e) { console.warn("panel unavailable", e); unavail(d); } return d; };
  const cotKeys = (meta.asset_cot[key] || []).slice();
  let cotNote = "";
  if (!cotKeys.length && a.class === "fx") { const [b, q] = [key.slice(0, 3), key.slice(3)]; [b, q].forEach((c) => CCY_COT[c] && cotKeys.push(CCY_COT[c])); cotNote = "Score uses base − quote (USD counted as 0)."; }
  const walls = {};
  for (let i = cotKeys.length - 1; i >= 0; i--) if (!cot[cotKeys[i]]) { cotNote += ` (${cotKeys[i]} COT unavailable this run)`; cotKeys.splice(i, 1); }

  build.positioning = () => {
  if (!cotKeys.length) { cp.innerHTML = `<div class="unavail"><h3>No COT data for this market</h3><p>No CFTC futures series maps to ${esc(name)}, or it failed to refresh this run.</p></div>`; return; }
  chartCard((d) => {
    const ss = cotKeys.map((k, i) => ({ name: cotName(k), color: COT_COLORS[i], d: cot[k].d, v: cot[k].net_pct_oi, step: true }));
    lineChart(d, { title: "Speculative positioning (COT)", sub: `CFTC non-commercial net position as % of open interest. ${cotNote} ${key === "US10Y" ? "US10Y uses 10Y T-note futures, inverted (the asset is the yield)." : ""}`, series: ss, zero: true, fmt: (v) => num(v, 1) + "%", yFmt: (v) => v + "%", defaultRange: "5Y", source: cotKeys.map((k) => srcLine(cot[k].meta)).join("<br>") });
  }, cp);
  chartCard((d) => {
    const ss = cotKeys.map((k, i) => ({ name: cotName(k) + " · 3y pct", color: COT_COLORS[i], d: cot[k].d, v: cot[k].pct3y, step: true }));
    lineChart(d, { title: "Positioning percentile (3-year)", sub: "Where today’s net position sits in its own last three years. Above ~95 or below ~5 flags a crowded trade (a warning only; not scored).", series: ss, yMin: 0, yMax: 100, fmt: (v) => num(v, 0), bands: [{ y: 95, label: "crowded long", color: "#e9c46a88" }, { y: 5, label: "crowded short", color: "#e9c46a88" }], defaultRange: "5Y", source: srcLine(cot[cotKeys[0]].meta) });
  }, cp);
  };

  build.drivers = () => {
  const spr = macro.spreads, sentM = sent;
  const lc = (host, mk) => chartCard((d) => lineChart(d, mk()));
  if (a.class === "metal") {
    const rY = spr.DFII10; lc(0, () => ({ title: "10Y real yield (TIPS)", sub: "Gold’s main macro driver: higher real yields are a headwind.", series: [{ name: "Real yield", color: "#ff9f6b", d: rY.d, v: rY.v }], fmt: (v) => num(v, 2) + "%", yFmt: (v) => v + "%", zero: true, defaultRange: "5Y", source: srcLine(rY.meta) }));
    const u = spr.DTWEXBGS; lc(0, () => ({ title: "US dollar (Fed broad trade-weighted index)", sub: "Open data stand-in for the dollar; the score itself uses a market DXY trend.", series: [{ name: "Broad USD index", color: "#7fd6e8", d: u.d, v: u.v }], fmt: (v) => num(v, 1), defaultRange: "5Y", source: srcLine(u.meta) }));
    const g = sent.gpr; lc(0, () => ({ title: "Geopolitical risk (Caldara–Iacoviello GPR, 30-day average)", sub: `Latest ${num(g.latest_ma30, 0)} · ${num(g.pct3y, 0)}th percentile over 3 years. High risk is gold-supportive.`, series: [{ name: "GPR 30d", color: "#f58ac0", d: g.d, v: g.v }], fmt: (v) => num(v, 0), defaultRange: "5Y", source: srcLine(g.meta) + " · " + esc(g.cite) }));
  } else if (a.class === "fx") {
    const [b, q] = [key.slice(0, 3), key.slice(3)];
    const ps = [b, q].map((c, i) => ({ name: `${c} policy rate`, color: COT_COLORS[i], ...macro.policy[c], step: true })).filter((s) => s.d);
    lc(0, () => ({ title: "Policy rates", sub: `Carry: ${b} ${num(macro.policy[b].latest, 2)}% vs ${q} ${num(macro.policy[q].latest, 2)}% → differential ${sgn(macro.policy[b].latest - macro.policy[q].latest)} pp.`, series: ps, fmt: (v) => num(v, 2) + "%", yFmt: (v) => v + "%", zero: true, defaultRange: "5Y", source: srcLine(macro.policy[b].meta) }));
    const ms = [b, q].map((c, i) => macro.strength[c] ? { name: `${c} macro momentum`, color: COT_COLORS[i], d: macro.strength[c].d, v: macro.strength[c].macro } : null).filter(Boolean);
    const missing = [b, q].filter((c) => !macro.strength[c]);
    chartCard((d) => {
      if (!ms.length) { d.innerHTML = `<div class="unavail"><h3>Macro momentum</h3><p>No macro index for ${b} or ${q}: no fresh free series for jobs, inflation and growth (see Macro).</p></div>`; return; }
      lineChart(d, { title: "Macro momentum index (own method)", sub: `${missing.length ? missing.join(", ") + " have no macro index (unavailable). " : ""}Positive = jobs / inflation / growth momentum strengthening versus its own history. Not a surprise index.`, series: ms, fmt: (v) => sgn(v, 1), zero: true, defaultRange: "5Y", source: "Computed from Eurostat, ONS, FRED/OECD (see Macro for per-country inputs)" });
    });
  } else if (a.class === "index" || a.class === "oil") {
    const vx = sent.vix; lc(0, () => ({ title: "VIX (volatility)", sub: `Latest ${num(vx.latest, 2)} on ${fmtDate(vx.latest_date)}.`, series: [{ name: "VIX close", color: "#8fb4ff", d: vx.d, v: vx.v }], fmt: (v) => num(v, 1), defaultRange: "5Y", source: srcLine(vx.meta) }));
    if (a.class === "index") {
      const e = sent.putcall.equity; lc(0, () => ({ title: "Equity put/call — 3y percentile of 10-day average", sub: `Derived percentile only (raw Cboe series not republished). Latest ${num(e.pct3y, 0)}th. Contrarian: high = fearful.`, series: [{ name: "Percentile", color: "#c79bff", d: e.pct_hist.d, v: e.pct_hist.v }], yMin: 0, yMax: 100, fmt: (v) => num(v, 0), defaultRange: "5Y", source: srcLine(e.meta) }));
    } else { const u = spr.DTWEXBGS; lc(0, () => ({ title: "US dollar (Fed broad trade-weighted index)", series: [{ name: "Broad USD index", color: "#7fd6e8", d: u.d, v: u.v }], fmt: (v) => num(v, 1), defaultRange: "5Y", source: srcLine(u.meta) })); }
  } else if (a.class === "yield") {
    lc(0, () => ({ title: "Treasury yields", sub: "2-year and 10-year constant-maturity yields.", series: [spr.DGS10, spr.DGS2].map((s, i) => ({ name: s.label, color: COT_COLORS[i], d: s.d, v: s.v })), fmt: (v) => num(v, 2) + "%", yFmt: (v) => v + "%", defaultRange: "5Y", source: srcLine(spr.DGS10.meta) }));
    lc(0, () => ({ title: "10Y − 2Y spread and real yield", series: [spr.T10Y2Y, spr.DFII10].map((s, i) => ({ name: s.label, color: ["#62d6b4", "#ff9f6b"][i], d: s.d, v: s.v })), fmt: (v) => num(v, 2), zero: true, defaultRange: "5Y", source: srcLine(spr.T10Y2Y.meta) }));
  }
  const wt = WALL_FOR[key];
  if (wt) { walls[wt] = sent.walls[wt]; const w = document.createElement("div"); w.innerHTML = wallsCard(wt, sent.walls[wt], WALL_NAME[wt]); dv.appendChild(w.firstElementChild); }
  [...dv.querySelectorAll(".card")].length || (dv.innerHTML = `<div class="unavail"><h3>No driver data</h3><p>None of the driver sources are available this run.</p></div>`);
  wireWalls(dv, walls);
  };

  build.evidence = async () => {
    const host = main.querySelector("#evid");
    let bt = null; try { bt = await load("backtest"); } catch { /* shown as unavailable */ }
    const p = bt?.per_asset?.[key];
    if (!p) { host.innerHTML = `<div class="unavail"><h3>No evidence for this market</h3><p>${bt?.unavailable ? "The evidence file could not be built this run." : "Forward-return statistics need a price history that we use only privately, and this market (a cross, or a yield) is not covered. See the Evidence page for what is."}</p></div>`; return; }
    host.innerHTML = `<div class="card"><div class="stats">
      <div class="stat"><span class="k">Rank corr., next 21 days, 2018–23 (tuning window)</span><span class="v">${p.rank_corr_21d_in_sample == null ? "—" : sgn(p.rank_corr_21d_in_sample, 2)}</span></div>
      <div class="stat"><span class="k">Rank corr., next 21 days, 2024 onward (held out)</span><span class="v">${p.rank_corr_21d_oos == null ? "—" : sgn(p.rank_corr_21d_oos, 2)}</span></div>
      <div class="stat"><span class="k">Rank corr., whole history</span><span class="v">${sgn(p.rank_corr_21d, 2)}</span></div>
      <div class="stat"><span class="k">Avg 21-day move after bullish days (≥ +2)</span><span class="v">${p.mean_ret_bull_21d == null ? "—" : sgn(p.mean_ret_bull_21d, 2) + "%"}</span></div>
      <div class="stat"><span class="k">Avg 21-day move after bearish days (≤ −2)</span><span class="v">${p.mean_ret_bear_21d == null ? "—" : sgn(p.mean_ret_bear_21d, 2) + "%"}</span></div>
      <div class="stat"><span class="k">Days used</span><span class="v">${p.n.toLocaleString("en-GB")}</span></div></div>
      <p class="note" style="margin-top:12px">${p.n_bull} bullish and ${p.n_bear} bearish days between ${fmtDate(p.from)} and ${fmtDate(p.to)}. Correlation near zero means the score has not lined up with the following month’s move in this sample; a negative value means it lined up the other way. Windows overlap, so treat small differences as noise. ${esc(bt.note)}</p>
      <div class="src-line">Computed by Perigee from its own reconstructed score history and a private price series; only these aggregates are published.</div></div>`;
  };

  // tabs (deep-linkable: #/asset/KEY/<tab>)
  const built = new Set(), tabs = [...main.querySelectorAll('[role="tab"]')];
  const show = async (id, push) => {
    if (!TABS.some((t) => t[0] === id)) id = "breakdown";
    tabs.forEach((t) => { const on = t.dataset.tab === id; t.setAttribute("aria-selected", on); t.tabIndex = on ? 0 : -1; });
    main.querySelectorAll(".tabpanel").forEach((p) => { p.hidden = p.id !== "panel-" + id; });
    if (!built.has(id) && build[id]) { built.add(id); try { await build[id](); } catch (e) { console.warn("tab failed", id, e); const pn = main.querySelector("#panel-" + id); pn.insertAdjacentHTML("beforeend", `<div class="unavail" style="margin-top:12px"><h3>Not available this run</h3><p>This section failed to build; nothing is estimated in its place.</p></div>`); } }
    if (push) history.replaceState(null, "", `#/asset/${encodeURIComponent(key)}${id === "breakdown" ? "" : "/" + id}`);
  };
  main.querySelector(".tabs").addEventListener("click", (e) => { const b = e.target.closest("[role=tab]"); if (b) show(b.dataset.tab, true); });
  main.querySelector(".tabs").addEventListener("keydown", (e) => {
    const i = tabs.indexOf(document.activeElement); if (i < 0) return;
    const n = e.key === "ArrowRight" ? (i + 1) % tabs.length : e.key === "ArrowLeft" ? (i + tabs.length - 1) % tabs.length : e.key === "Home" ? 0 : e.key === "End" ? tabs.length - 1 : -1;
    if (n >= 0) { e.preventDefault(); tabs[n].focus(); show(tabs[n].dataset.tab, true); }
  });
  await show(sub || "breakdown", false);
  return `${name}`;
}

function compCard(k, c, asOf) {
  const old = c.age_days >= 30;
  const inputs = Object.entries(c.inputs).filter(([, v]) => v != null);
  return `<article class="card comp" aria-label="${esc(COMP[k])}">
    <div class="comp-h"><h3>${esc(COMP[k])}</h3>${c.reference_only ? '<span class="chip na" title="Tuned out in v1.1: still computed and shown, but it does not move the total">reference only · weight 0%</span>' : `<span class="chip">weight ${Math.round(c.effective_weight * 100)}%</span>`}<span class="score ${cls(c.score)}">${sgn(c.score, 2)}</span></div>
    ${dbar(c.score, true)}
    <p class="note">${esc(c.note)}</p>
    ${EXPLAIN[k] ? `<details class="explain"><summary>How this is scored</summary><p>${esc(EXPLAIN[k])}</p></details>` : ""}
    <dl class="kv">${inputs.map(([i, v]) => { const [l, u] = label(i); return `<div><dt>${esc(l)}${u ? ` <span class="faint">· ${esc(u)}</span>` : ""}</dt><dd>${fmtV(i, v)}</dd></div>`; }).join("")}</dl>
    ${c.withheld ? `<p class="note"><span class="chip na">withheld</span> ${esc(c.withheld)}</p>` : ""}
    <div class="srcs"><span class="${old ? "age-warn" : ""}"><b>As of ${fmtDate(c.as_of)}</b> · ${c.age_days} day${c.age_days === 1 ? "" : "s"} old${old ? " (stale-ish)" : ""}</span>
      ${c.sources.map((s) => `<span><a href="${esc(s.source_url)}" target="_blank" rel="noopener noreferrer">${esc(s.source_name)}</a>${s.status !== "ok" ? ` <span class="chip warn">${esc(s.status)}</span>` : ""}${s.terms_risk ? ' <span class="chip warn" title="Only derived scores are published">derived only</span>' : ""} · data to ${fmtDate(s.source_asof)}</span>`).join("")}</div>
  </article>`;
}
