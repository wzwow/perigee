import { load } from "../data.js";
import { esc, fmtDate, num, sgn, cls } from "../ui.js";

export async function render(main, _a, { scores: sc }) {
  let B = null; try { B = await load("backtest"); } catch (e) { console.warn(e); }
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
  const pa = Object.entries(B.per_asset).map(([k, p]) => ({ k, name: sc.assets[k]?.display || k, ...p }));
  const st = { key: "rank_corr_21d", dir: -1 };
  main.innerHTML = `
  <section aria-labelledby="t"><p class="eyebrow">Evidence · in-sample, reconstructed history</p><h1 id="t">Does the score line up with what happened next?</h1>
    <p class="lede">A plain look at how each score bucket was followed by price moves, ${fmtDate(B.from)} to ${fmtDate(B.to)}, across ${B.assets.length} markets. This is a description of the past, not a forecast and not a trading result.</p></section>
  <section class="sec"><div class="card"><h2 style="font-size:1.4rem;margin-bottom:8px">What it shows</h2><p style="margin:0 0 10px">${esc(verdict)}</p>
    <p class="note" style="margin:0">Pooled rank correlation between the daily score and the next 21-day move: <b class="num">${sgn(B.pooled_rank_corr_21d, 3)}</b> (0 = no relationship; the sign shows the direction). We publish this even though it is unflattering: a macro-bias score is a way to see context in one place, and these numbers are why Perigee does not call any score a signal.</p></div></section>

  <section class="sec" aria-labelledby="bk"><div class="sec-h"><div><h2 id="bk">By score bucket</h2><p>Average price change after days when a market’s score sat in each bucket (pooled over all markets). Bars show the 21-day mean with ±1 standard error.</p></div></div>
    <div class="card"><div class="tscroll" tabindex="0" role="region" aria-label="Forward returns by score bucket, scrollable"><table class="tbl"><thead><tr><th>Bucket</th><th class="r">Days</th><th class="r">5d mean</th><th class="r">5d up-share</th><th class="r">21d mean</th><th class="r">21d ±SE</th><th class="r">21d up-share</th><th style="min-width:180px">21d mean (bar)</th></tr></thead>
      <tbody>${B.buckets.map((b) => `<tr><th scope="row" style="text-align:left">${esc(b.bucket)} <span class="faint small">${b.lo == null ? "< " + b.hi : b.hi == null ? "≥ " + b.lo : b.lo + " to " + b.hi}</span></th><td class="r num">${b.days.toLocaleString("en-GB")}</td>
        <td class="r num ${cls(b.h5.mean)}">${b.h5.mean == null ? "—" : sgn(b.h5.mean, 2) + "%"}</td><td class="r num">${b.h5.up_share == null ? "—" : num(b.h5.up_share, 0) + "%"}</td><td class="r num ${cls(b.h21.mean)}">${b.h21.mean == null ? "—" : sgn(b.h21.mean, 2) + "%"}</td><td class="r num">${b.h21.se == null ? "—" : "±" + num(b.h21.se, 2)}</td><td class="r num">${b.h21.up_share == null ? "—" : num(b.h21.up_share, 0) + "%"}</td><td>${bar(b)}</td></tr>`).join("")}</tbody></table></div></div>
    <p class="small muted" style="margin:10px 0 0">“Up-share” is the percentage of days followed by a rise. Markets drift up over this period, so compare buckets with each other and with the neutral row, not with zero.</p></section>

  <section class="sec" aria-labelledby="pm"><div class="sec-h"><div><h2 id="pm">By market</h2><p>Click a header to sort. Correlation is a rank (Spearman) correlation between the score and the following 21-day price change.</p></div></div>
    <div class="card"><div class="tscroll" tabindex="0" role="region" aria-label="Evidence by market, scrollable"><table class="tbl" id="pa"></table></div></div></section>

  <section class="sec"><div class="card flat"><h3 style="margin-bottom:6px">How to read this, and what it cannot tell you</h3><p class="note">${esc(B.note)}</p>
    <ul class="note" style="margin:10px 0 0;padding-left:18px"><li>FX crosses and the US 10Y yield are not included because they need price series we do not use for this purpose; the markets listed are.</li><li>History runs on today’s rules, so rule choices made after seeing the sample can flatter it. It is not an out-of-sample test.</li><li>A live, append-only log of scores starts at the first scheduled run; that will be the honest record over time.</li></ul></div></section>`;
  const th = (k, l, r = true) => `<th class="${r ? "r" : ""}" aria-sort="${st.key === k ? (st.dir > 0 ? "ascending" : "descending") : "none"}"><button type="button" class="sortb" data-k="${k}">${l}<span aria-hidden="true">${st.key === k ? (st.dir > 0 ? " ▲" : " ▼") : ""}</span></button></th>`;
  const draw = () => {
    pa.sort((x, y) => (st.key === "name" ? x.name.localeCompare(y.name) * st.dir : ((x[st.key] ?? -9e9) - (y[st.key] ?? -9e9)) * st.dir));
    document.getElementById("pa").innerHTML = `<thead><tr>${th("name", "Market", false)}${th("n", "Days")}${th("rank_corr_21d", "Rank corr. (21d)")}${th("mean_ret_bull_21d", "Avg 21d after bullish")}${th("mean_ret_bear_21d", "Avg 21d after bearish")}${th("n_bull", "Bullish days")}${th("n_bear", "Bearish days")}</tr></thead>
      <tbody>${pa.map((p) => `<tr><th scope="row" style="text-align:left"><a href="#/asset/${p.k}/evidence">${esc(p.name)}</a></th><td class="r num">${p.n.toLocaleString("en-GB")}</td><td class="r num ${cls(p.rank_corr_21d, 0.02)}">${sgn(p.rank_corr_21d, 3)}</td>
      <td class="r num ${cls(p.mean_ret_bull_21d)}">${p.mean_ret_bull_21d == null ? "—" : sgn(p.mean_ret_bull_21d, 2) + "%"}</td><td class="r num ${cls(p.mean_ret_bear_21d)}">${p.mean_ret_bear_21d == null ? "—" : sgn(p.mean_ret_bear_21d, 2) + "%"}</td><td class="r num">${p.n_bull}</td><td class="r num">${p.n_bear}</td></tr>`).join("")}</tbody>`;
  };
  main.querySelector("#pa").addEventListener("click", (e) => { const b = e.target.closest("button.sortb"); if (!b) return; if (st.key === b.dataset.k) st.dir = -st.dir; else { st.key = b.dataset.k; st.dir = b.dataset.k === "name" ? 1 : -1; } draw(); main.querySelector(`#pa button[data-k="${st.key}"]`)?.focus(); });
  draw();
  return "Evidence";
}
