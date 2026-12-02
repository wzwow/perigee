import { load } from "../data.js";
import { esc, fmtDate, num, sgn, cls, COMP, COMP_SHORT } from "../ui.js";


const H = ["5", "20", "60"];
const icTxt = (e, h) => (e?.ic?.[h] == null ? "—" : `<span class="num ${cls(e.ic[h], 0.02)}">${sgn(e.ic[h], 2)}</span><span class="faint small"> ±${num(e.ic_se[h], 2)}</span>`);
const pct0 = (x) => (x == null ? "—" : num(x * 100, 0) + "%");
const wTxt = (w, comps) => comps.map((c) => `${COMP_SHORT[c] || c} ${Math.round((w[c] ?? 0) * 100)}`).join(" · ");

function tuningHtml(T, B) {
  const g = T.groups, gold = g.gold, ge = gold.eval, ov = T.overall;
  const adopted = Object.entries(T.shipped_choice).filter(([k, v]) => v === "tuned" && k !== "gold" && k !== "metals").map(([k]) => k);
  const gm = (nm, p) => ge[nm][p];
  const goldRows = ["original", "tuned"].map((nm) => `<tr><th scope="row" style="text-align:left">${nm === "original" ? "Original (v1.0, shipped)" : "Tuned candidate (not shipped)"}</th>
    <td class="small">${wTxt(gold.weights[nm], gold.components)}</td>
    ${H.map((h) => `<td class="r">${icTxt(gm(nm, "train"), h)}</td>`).join("")}${H.map((h) => `<td class="r">${icTxt(gm(nm, "test"), h)}</td>`).join("")}
    <td class="r num">${pct0(gm(nm, "test").hit_rate["20"])} <span class="faint small">vs ${pct0(gm(nm, "test").base_up_share["20"])} up</span></td>
    <td class="r num">${num(gm(nm, "test").turnover_abs_change_per_day, 2)} · ${num(gm(nm, "test").bias_flips_per_year, 0)}/yr</td></tr>`).join("");
  const grpRows = Object.entries(g).filter(([k]) => k !== "metals").map(([k, v]) => {
    const e = v.eval, w = v.walk_forward, shipped = T.shipped_choice[k] === "tuned";
    return `<tr><th scope="row" style="text-align:left">${esc({ fx: "FX (21 pairs)", gold: "Gold", energy: "WTI crude", indices: "Equity indices (3)", rates: "US 10Y yield" }[k] || k)}</th>
      <td>${shipped ? '<span class="chip gold">tuned weights shipped</span>' : '<span class="chip">original kept</span>'}</td>
      <td class="small">${wTxt(v.weights[shipped ? "tuned" : "original"], v.components)}</td>
      <td class="r num">${sgn(e.original.train.ic_mean, 2)} → ${sgn(e.tuned.train.ic_mean, 2)}</td><td class="r num">${sgn(e.original.test.ic_mean, 2)} → ${sgn(e.tuned.test.ic_mean, 2)}</td>
      <td class="r num">${sgn(w.original_same_period.ic_mean, 2)} → ${sgn(w.tuned_walk_forward.ic_mean, 2)}</td></tr>`;
  }).join("");
  const ovRows = [["original", "Original v1.0 weights"], ["shipped", "Shipped v1.1 weights"]].flatMap(([nm, lbl]) => [["train", "Tuning window 2018–2023 (in-sample)"], ["test", "Held-out 2024–2026 (out-of-sample)"]].map(([p, pl]) => {
    const e = ov[nm][p];
    return `<tr><th scope="row" style="text-align:left">${lbl}</th><td class="small">${pl}</td>${H.map((h) => `<td class="r">${icTxt(e, h)}</td>`).join("")}<td class="r num ${cls(e.ic_mean, 0.01)}">${sgn(e.ic_mean, 3)}</td><td class="r num">${sgn(e.pooled_rank_corr_20d, 3)}</td><td class="r num">${pct0(e.hit_rate["20"])}</td><td class="r num">${num(e.turnover_abs_change_per_day, 2)}</td></tr>`;
  }));
  const sc = gold.single_component_ic;
  const signRows = gold.components.map((c) => { const a = sc.train[c], b = sc.test[c], m = (x) => x.reduce((s, y) => s + y, 0) / x.length;
    return `<tr><th scope="row" style="text-align:left">${esc(COMP[c] || c)}</th><td class="r num ${cls(m(a), 0.01)}">${sgn(m(a), 2)}</td><td class="r num ${cls(m(b), 0.01)}">${sgn(m(b), 2)}</td><td class="small">${(Math.abs(m(a)) < 0.02 || Math.abs(m(b)) < 0.02) ? "about zero in one period" : Math.sign(m(a)) === Math.sign(m(b)) ? (m(a) > 0 ? "positive in both" : "negative in both") : "sign flips between periods"}</td></tr>`; }).join("");
  const gc = T.gold_current, L = gold.landscape;
  return `
  <section class="sec" aria-labelledby="tn"><div class="sec-h"><div><p class="eyebrow">Weight tuning · method v1.1</p><h2 id="tn">Did re-weighting help? Mostly no, and where it did, barely</h2></div></div>
    <div class="card ev-note"><p style="margin:0 0 8px">We tested whether different component weights would have lined up better with later price moves. The rules were fixed before looking at results: weights tuned on <b>2018–2023</b> only, then judged on <b>2024–${esc((T.test[1] || "").slice(0, 4))}</b> that the tuning never saw, plus an expanding-window walk-forward refit each year from 2021. A tuned set replaced the original only if it beat it by at least ${num(T.adopt_min_gain, 2)} rank IC both out-of-sample and in the walk-forward, and was positive out of sample.</p>
      <p style="margin:0 0 8px"><b>Gold:</b> the tuned set (${esc(wTxt(gold.weights.tuned, gold.components))}) looked better out of sample (rank IC ${sgn(ge.tuned.test.ic_mean, 2)} vs ${sgn(ge.original.test.ic_mean, 2)}) but not in the walk-forward (${sgn(gold.walk_forward.tuned_walk_forward.ic_mean, 2)} vs ${sgn(gold.walk_forward.original_same_period.ic_mean, 2)}), and the best weights jumped around from year to year. <b>The original gold weights were kept.</b> Gold’s score today is <b class="num">${sgn(gc.original, 2)}</b> (original) versus ${sgn(gc.tuned, 2)} under the rejected set.</p>
      <p style="margin:0">Overall, ${adopted.length ? `only ${adopted.map((a) => ({ energy: "WTI crude", indices: "the equity indices" }[a] || a)).join(" and ")} passed the rule` : "no group passed the rule"}. Across all 28 markets the score still shows <b>no reliable relationship</b> with later returns out of sample (mean rank IC ${sgn(ov.shipped.test.ic_mean, 2)}, was ${sgn(ov.original.test.ic_mean, 2)}). The result is “less wrong”, not “predictive”. FX, 21 of the 28 markets, stayed negative in both periods.</p></div>
    <h3 style="margin:22px 0 8px">Gold: original versus tuned candidate</h3>
    <div class="card"><div class="tscroll" tabindex="0" role="region" aria-label="Gold tuning results, scrollable"><table class="tbl"><thead><tr><th rowspan="2">Weights</th><th rowspan="2">Components (%)</th><th colspan="3" class="r">Rank IC, in-sample 2018–23</th><th colspan="3" class="r">Rank IC, out-of-sample 2024–26</th><th rowspan="2" class="r">OOS hit rate, 20d</th><th rowspan="2" class="r">Turnover</th></tr><tr>${H.concat(H).map((h) => `<th class="r">${h}d</th>`).join("")}</tr></thead><tbody>${goldRows}</tbody></table></div></div>
    <p class="small muted" style="margin:10px 0 0">Rank IC = rank correlation between the score and the following 5, 20 or 60 weekday move (± is roughly one standard error from the overlapping windows, and is optimistic). A hit is a day with |score| ≥ 2 whose sign matched the later move; gold rose in ${pct0(gm("original", "test").base_up_share["20"])} of 20-day windows in 2024–26, so a high hit rate there mostly reflects the rally, which is why the base rate is shown. Turnover = average daily score change · bias-bucket flips per year. Walk-forward IC (mean of horizons, 2021–2026): original ${sgn(gold.walk_forward.original_same_period.ic_mean, 3)}, tuned ${sgn(gold.walk_forward.tuned_walk_forward.ic_mean, 3)}. Across the ${num(gold.grid_size, 0)} weight combinations tried for gold, the in-sample ranking did predict the out-of-sample ranking (rank correlation ${num(L.train_vs_test_rank_corr_across_grid, 2)}), the original sat at the ${num(L.test_ic_percentile_of_original, 0)}th percentile of out-of-sample results and the tuned set at the ${num(L.test_ic_percentile_of_tuned, 0)}th, but 2024–26 is one strong gold regime, so that agreement is weak evidence.</p>
    <div class="grid g2" style="margin-top:16px"><div class="card"><h3 style="margin-bottom:8px">Gold components on their own (sign check)</h3><div class="tscroll" tabindex="0" role="region" aria-label="Single component rank IC for gold"><table class="tbl"><thead><tr><th>Component</th><th class="r">IC 2018–23</th><th class="r">IC 2024–26</th><th>Consistency</th></tr></thead><tbody>${signRows}</tbody></table></div>
      <p class="small muted" style="margin:10px 0 0">Mean rank IC across 5/20/60-day horizons. Geopolitical risk (the sentiment component, 8% weight) has been negative in both periods, so we looked at flipping it. We did not: it is a small weight, a sign flip chosen from the same data would be tuning on the answer, and the tuned candidate already gives it zero weight.</p></div>
      <div class="card"><h3 style="margin-bottom:8px">What we deliberately did not do</h3><ul class="note" style="margin:0;padding-left:18px"><li>No per-asset sets beyond asset-class groups (gold was tested alone and as part of metals).</li><li>No sign flips, no negative weights, and no change to any component’s formula or lookback.</li><li>No refit on the held-out years: the shipped weights are exactly the ones validated.</li><li>Macro series are today’s revised vintages, so past macro scores carry mild look-ahead. COT is lagged to its release and prices use the close, but the reconstruction is not a live record.</li></ul></div></div>
    <h3 style="margin:22px 0 8px">Every asset group</h3>
    <div class="card"><div class="tscroll" tabindex="0" role="region" aria-label="Tuning results by asset group, scrollable"><table class="tbl"><thead><tr><th>Group</th><th>Decision</th><th>Weights now (%)</th><th class="r">IC 2018–23<br><span class="faint">orig → tuned</span></th><th class="r">IC 2024–26<br><span class="faint">orig → tuned</span></th><th class="r">Walk-forward IC<br><span class="faint">orig → tuned</span></th></tr></thead><tbody>${grpRows}</tbody></table></div></div>
    <p class="small muted" style="margin:10px 0 0">IC = mean of the 5/20/60-day rank ICs, averaged over the markets in the group. The indices set is sentiment only (put/call and VIX), so S&amp;P 500, Nasdaq-100 and Dow now share one score and agreement is no longer informative; the other components are still shown, greyed, for reference. Both shipped sets have a positive out-of-sample IC, but it sits well inside its error band, so fitted noise cannot be ruled out. FX, gold, silver and the 10Y keep the original weights.</p>
    <h3 style="margin:22px 0 8px">All 28 markets together</h3>
    <div class="card"><div class="tscroll" tabindex="0" role="region" aria-label="Overall tuning results, scrollable"><table class="tbl"><thead><tr><th>Weights</th><th>Period</th><th class="r">5d</th><th class="r">20d</th><th class="r">60d</th><th class="r">Mean IC</th><th class="r">Pooled corr. 20d</th><th class="r">Hit rate 20d</th><th class="r">Turnover</th></tr></thead><tbody>${ovRows.join("")}</tbody></table></div></div>
    <p class="small muted" style="margin:10px 0 0">Mean IC improved out of sample (${sgn(ov.original.test.ic_mean, 3)} → ${sgn(ov.shipped.test.ic_mean, 3)}) but pooled correlation, which mixes markets, did not (${sgn(ov.original.test.pooled_rank_corr_20d, 3)} → ${sgn(ov.shipped.test.pooled_rank_corr_20d, 3)}), and hit rates stay at about a coin flip. Computed ${esc(T.generated_at.slice(0, 10))} by <code>python -m research.tune_weights</code>; only aggregates are published.</p></section>`;
}

export async function render(main, _a, { scores: sc }) {
  let B = null; try { B = await load("backtest"); } catch (e) { console.warn(e); }
  let T = null; try { T = await load("tuning"); if (!T.groups) T = null; } catch (e) { console.warn(e); }
  if (!B || !B.buckets) {
    main.innerHTML = `<section><p class="eyebrow">Evidence</p><h1 id="t">Does the score line up with what happened next?</h1><div class="unavail" style="margin-top:20px"><h3>Not available this run</h3><p>The evidence file could not be built (it needs a private price history that was unavailable). Nothing is estimated in its place.</p></div></section>`;
    return "Evidence";
  }
  const bull = B.buckets.find((b) => b.bucket === "Bullish"), bear = B.buckets.find((b) => b.bucket === "Bearish");
  const sb = B.buckets.find((b) => b.bucket === "Strong bullish"), sr = B.buckets.find((b) => b.bucket === "Strong bearish");
  const spread = (a, b, h) => (a[h].mean == null || b[h].mean == null ? null : a[h].mean - b[h].mean);
  const sp = spread(bull, bear, "h21"), se = bull.h21.se != null && bear.h21.se != null ? Math.hypot(bull.h21.se, bear.h21.se) : null;
  const verdict = sp == null ? "Not enough days in the bullish and bearish buckets to compare." :
    Math.abs(sp) < 2 * (se ?? Infinity) ? `After bullish days, markets moved on average ${sgn(sp, 2)} percentage points versus after bearish days over the next 21 trading days, a gap that is within about two standard errors (≈ ±${num(2 * se, 2)}). In this sample the score does not separate what followed.`
      : `After bullish days, markets moved on average ${sgn(sp, 2)} percentage points versus after bearish days over the next 21 trading days; that gap is larger than two standard errors (≈ ±${num(2 * se, 2)}), ${sp > 0 ? "in the direction the score implies" : "but in the opposite direction to what the score implies"}.`;
  const mx = Math.max(0.5, ...B.buckets.map((b) => Math.abs(b.h21.mean ?? 0) + (b.h21.se ?? 0)));
  const bar = (b) => { const m = b.h21.mean; if (m == null) return '<span class="faint">—</span>'; const w = Math.min(50, (Math.abs(m) / mx) * 50), e = Math.min(50, ((b.h21.se || 0) / mx) * 50);
    return `<div class="ebar" role="img" aria-label="mean ${sgn(m, 2)} percent, standard error ${num(b.h21.se, 2)}"><i class="${m >= 0 ? "p" : "n"}" style="${m >= 0 ? "left:50%" : `right:50%`};width:${w}%"></i><u style="left:${50 + (m >= 0 ? 1 : -1) * w - e}%;width:${2 * e}%"></u></div>`; };
  const bucketRows = (bk) => bk.map((b) => `<tr><th scope="row" style="text-align:left">${esc(b.bucket)} <span class="faint small">${b.lo == null ? "< " + b.hi : b.hi == null ? "≥ " + b.lo : b.lo + " to " + b.hi}</span></th><td class="r num">${b.days.toLocaleString("en-GB")}</td>
        <td class="r num ${cls(b.h5.mean)}">${b.h5.mean == null ? "—" : sgn(b.h5.mean, 2) + "%"}</td><td class="r num">${b.h5.up_share == null ? "—" : num(b.h5.up_share, 0) + "%"}</td><td class="r num ${cls(b.h21.mean)}">${b.h21.mean == null ? "—" : sgn(b.h21.mean, 2) + "%"}</td><td class="r num">${b.h21.se == null ? "—" : "±" + num(b.h21.se, 2)}</td><td class="r num">${b.h21.up_share == null ? "—" : num(b.h21.up_share, 0) + "%"}</td><td>${bar(b)}</td></tr>`).join("");
  const pa = Object.entries(B.per_asset).map(([k, p]) => ({ k, name: sc.assets[k]?.display || k, ...p }));
  const st = { key: "rank_corr_21d_oos", dir: -1 };
  main.innerHTML = `
  <section aria-labelledby="t"><p class="eyebrow">Evidence · in-sample and held-out, reconstructed history</p><h1 id="t">Does the score line up with what happened next?</h1>
    <p class="lede">A plain look at how each score bucket was followed by price moves, ${fmtDate(B.from)} to ${fmtDate(B.to)}, across ${B.assets.length} markets. This is a description of the past, not a forecast and not a trading result. Everything is labelled in-sample (2018–2023, the window used for tuning) or out-of-sample (2024 onward).</p></section>
  ${T ? tuningHtml(T, B) : `<section class="sec"><div class="unavail"><h3>Weight-tuning results not available</h3><p>The tuning file is missing in this build.</p></div></section>`}
  <section class="sec"><div class="card"><h2 style="font-size:1.4rem;margin-bottom:8px">What it shows</h2><p style="margin:0 0 10px">${esc(verdict)}</p>
    <p class="note" style="margin:0">Pooled rank correlation between the daily score and the next 21-day move: <b class="num">${sgn(B.pooled_rank_corr_21d, 3)}</b> over the whole history, <b class="num">${sgn(B.pooled_rank_corr_21d_in_sample, 3)}</b> in-sample (2018–2023) and <b class="num">${sgn(B.pooled_rank_corr_21d_oos, 3)}</b> out-of-sample (2024 onward); it was −0.044 before the v1.1 re-weighting. Part of that improvement is fitted: the energy and index weights were chosen on 2018–2023, so the out-of-sample figure is the one to trust, and it is still negative. (0 = no relationship; the sign shows the direction.) We publish this even though it is unflattering: a macro-bias score is a way to see context in one place, and these numbers are why Perigee does not call any score a signal.</p></div></section>

  <section class="sec" aria-labelledby="bk"><div class="sec-h"><div><h2 id="bk">By score bucket</h2><p>Average price change after days when a market’s score sat in each bucket (pooled over 13 markets with a usable price history). Bars show the 21-day mean with ±1 standard error.</p></div><div class="seg" id="per" role="group" aria-label="Period"><button type="button" data-p="all" aria-pressed="true">Whole history</button><button type="button" data-p="in" aria-pressed="false">2018–2023 (tuning window)</button><button type="button" data-p="oos" aria-pressed="false">2024 onward (held out)</button></div></div>
    <div class="card"><div class="tscroll" tabindex="0" role="region" aria-label="Forward returns by score bucket, scrollable"><table class="tbl"><thead><tr><th>Bucket</th><th class="r">Days</th><th class="r">5d mean</th><th class="r">5d up-share</th><th class="r">21d mean</th><th class="r">21d ±SE</th><th class="r">21d up-share</th><th style="min-width:180px">21d mean (bar)</th></tr></thead>
      <tbody id="bkb"></tbody></table></div></div>
    <p class="small muted" style="margin:10px 0 0">“Up-share” is the percentage of days followed by a rise. Markets drift up over this period, so compare buckets with each other and with the neutral row, not with zero.</p></section>

  <section class="sec" aria-labelledby="pm"><div class="sec-h"><div><h2 id="pm">By market</h2><p>Click a header to sort. Correlation is a rank (Spearman) correlation between the score and the following 21-day price change.</p></div></div>
    <div class="card"><div class="tscroll" tabindex="0" role="region" aria-label="Evidence by market, scrollable"><table class="tbl" id="pa"></table></div></div></section>

  <section class="sec"><div class="card flat"><h3 style="margin-bottom:6px">How to read this, and what it cannot tell you</h3><p class="note">${esc(B.note)}</p>
    <ul class="note" style="margin:10px 0 0;padding-left:18px"><li>FX crosses and the US 10Y yield are not included because they need price series we do not use for this purpose; the markets listed are.</li><li>Component formulas and the original weights were set before any of this testing, but history runs on today’s rules, so choices made after seeing the sample can still flatter it. Only the 2024-onward column is out of sample, and only for the energy and index weights.</li><li>A live, append-only log of scores starts at the first scheduled run; that will be the honest record over time.</li></ul></div></section>`;
  const th = (k, l, r = true) => `<th class="${r ? "r" : ""}" aria-sort="${st.key === k ? (st.dir > 0 ? "ascending" : "descending") : "none"}"><button type="button" class="sortb" data-k="${k}">${l}<span aria-hidden="true">${st.key === k ? (st.dir > 0 ? " ▲" : " ▼") : ""}</span></button></th>`;
  const draw = () => {
    pa.sort((x, y) => (st.key === "name" ? x.name.localeCompare(y.name) * st.dir : ((x[st.key] ?? -9e9) - (y[st.key] ?? -9e9)) * st.dir));
    document.getElementById("pa").innerHTML = `<thead><tr>${th("name", "Market", false)}${th("n", "Days")}${th("rank_corr_21d_in_sample", "Rank corr. 2018–23")}${th("rank_corr_21d_oos", "Rank corr. 2024–26")}${th("rank_corr_21d", "Rank corr. all")}${th("mean_ret_bull_21d", "Avg 21d after bullish")}${th("mean_ret_bear_21d", "Avg 21d after bearish")}${th("n_bull", "Bullish days")}${th("n_bear", "Bearish days")}</tr></thead>
      <tbody>${pa.map((p) => `<tr><th scope="row" style="text-align:left"><a href="#/asset/${p.k}/evidence">${esc(p.name)}</a></th><td class="r num">${p.n.toLocaleString("en-GB")}</td><td class="r num ${cls(p.rank_corr_21d_in_sample, 0.02)}">${sgn(p.rank_corr_21d_in_sample, 3)}</td><td class="r num ${cls(p.rank_corr_21d_oos, 0.02)}">${sgn(p.rank_corr_21d_oos, 3)}</td><td class="r num ${cls(p.rank_corr_21d, 0.02)}">${sgn(p.rank_corr_21d, 3)}</td>
      <td class="r num ${cls(p.mean_ret_bull_21d)}">${p.mean_ret_bull_21d == null ? "—" : sgn(p.mean_ret_bull_21d, 2) + "%"}</td><td class="r num ${cls(p.mean_ret_bear_21d)}">${p.mean_ret_bear_21d == null ? "—" : sgn(p.mean_ret_bear_21d, 2) + "%"}</td><td class="r num">${p.n_bull}</td><td class="r num">${p.n_bear}</td></tr>`).join("")}</tbody>`;
  };
  main.querySelector("#pa").addEventListener("click", (e) => { const b = e.target.closest("button.sortb"); if (!b) return; if (st.key === b.dataset.k) st.dir = -st.dir; else { st.key = b.dataset.k; st.dir = b.dataset.k === "name" ? 1 : -1; } draw(); main.querySelector(`#pa button[data-k="${st.key}"]`)?.focus(); });
  const per = { all: B.buckets, in: B.buckets_in_sample, oos: B.buckets_oos };
  const drawB = (k) => { document.getElementById("bkb").innerHTML = bucketRows(per[k] || B.buckets); };
  main.querySelector("#per").addEventListener("click", (e) => { const b = e.target.closest("button"); if (!b) return; main.querySelectorAll("#per button").forEach((x) => x.setAttribute("aria-pressed", x === b)); drawB(b.dataset.p); });
  drawB("all");
  draw();
  return "Evidence";
}
