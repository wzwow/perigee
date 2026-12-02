import { esc, fmtDate, fmtSGT, num, big } from "../ui.js";

export const srcLine = (m, extra = "") => `Source: <a href="${esc(m.source_url)}" target="_blank" rel="noopener noreferrer">${esc(m.source_name)}</a> · data as of ${fmtDate(m.source_asof)} · fetched ${fmtSGT(m.fetched_at)}${m.status !== "ok" ? ` · <b>${esc(m.status)}</b>` : ""}${extra ? " · " + extra : ""}`;

export function gauge(pct, labelLo = "low", labelHi = "high") {
  return `<div class="gauge" role="img" aria-label="${num(pct, 0)}th percentile over 3 years"><b style="left:${Math.max(2, Math.min(98, pct))}%"></b></div><div class="gauge-l"><span>${labelLo}</span><b class="num" style="color:var(--ink2)">${num(pct, 0)}th pct</b><span>${labelHi}</span></div>`;
}

/** put/call walls card: top-OI strikes from a dated snapshot (derived; full chain not republished) */
export function wallsCard(t, w, title) {
  if (!w || !w.nearest) return `<div class="unavail"><h3>${esc(title || t)} option walls</h3><p>Not available (${esc(w?.status || "no data")}).</p></div>`;
  return `<article class="card walls" data-t="${esc(t)}" aria-label="${esc(t)} option walls">
    <div class="chart-h"><div><h3>${esc(title || t)} option walls</h3><p class="sub">Snapshot of open interest dated <b>${fmtDate(w.snapshot_date)}</b> — not live</p></div>
      <div class="seg" role="group" aria-label="Expiry scope"><button type="button" aria-pressed="true" data-s="nearest">Nearest expiry</button><button type="button" aria-pressed="false" data-s="all_expiries">All ${w.expiries.length} expiries</button></div></div>
    <div class="wb">${ladder(w.nearest)}</div>
    <p class="small muted" style="margin:10px 0 0">Nearest expiry ${fmtDate(w.nearest_expiry)}; the all-expiries scope covers ${fmtDate(w.expiries[0])} – ${fmtDate(w.expiries[w.expiries.length - 1])} only (the fetch holds the next ${w.expiries.length} expiries). Right-hand column = strike distance from the underlying at snapshot. Strikes within ±15%.</p>
    <div class="src-line">${srcLine(w.meta)} <span class="chip warn">derived only: top strikes</span></div></article>`;
}
function ladder(x) {
    const mx = Math.max(...x.call_walls.map((r) => r.oi), ...x.put_walls.map((r) => r.oi), 1);
    const row = (r, k) => `<div class="lrow"><span class="${k === "c" ? "pos" : "neg"}">${num(r.strike, r.strike % 1 ? 1 : 0)}</span><span class="bar" role="img" aria-label="${big(r.oi)} contracts open interest"><i class="${k}" style="width:${(r.oi / mx) * 100}%"></i></span><span>${big(r.oi)}</span><span class="d">${r.dist_pct > 0 ? "+" : r.dist_pct < 0 ? "−" : ""}${Math.abs(r.dist_pct).toFixed(1)}%</span></div>`;
    return `<p class="tag" style="margin:12px 0 6px">Call walls (highest call open interest)</p><div class="ladder">${x.call_walls.slice().sort((a, b) => b.strike - a.strike).map((r) => row(r, "c")).join("")}</div>
      <p class="tag" style="margin:14px 0 6px">Put walls (highest put open interest)</p><div class="ladder">${x.put_walls.slice().sort((a, b) => b.strike - a.strike).map((r) => row(r, "p")).join("")}</div>
      <p class="small muted" style="margin:12px 0 0">Total OI in view: calls <b class="num">${big(x.call_oi)}</b> · puts <b class="num">${big(x.put_oi)}</b> · put/call OI <b class="num">${num(x.put_oi / x.call_oi, 2)}</b></p>`;
}

/** delegate the nearest/all-expiries toggle for every .walls card under root */
export function wireWalls(root, walls) {
  root.addEventListener("click", (e) => {
    const b = e.target.closest(".walls .seg button"); if (!b) return;
    const card = b.closest(".walls"), w = walls[card.dataset.t];
    card.querySelectorAll(".seg button").forEach((x) => x.setAttribute("aria-pressed", x === b));
    card.querySelector(".wb").innerHTML = ladder(w[b.dataset.s]);
  });
}

export const WALL_T = ["GLD", "SLV", "USO", "SPY", "QQQ", "IWM", "DIA"];
export const WALL_NAME = { GLD: "Gold ETF (GLD)", SLV: "Silver ETF (SLV)", USO: "US Oil Fund (USO)", SPY: "S&P 500 ETF (SPY)", QQQ: "Nasdaq-100 ETF (QQQ)", IWM: "Russell 2000 ETF (IWM)", DIA: "Dow Jones ETF (DIA)" };
export const WALL_FOR = { XAUUSD: "GLD", XAGUSD: "SLV", WTI: "USO", SPX: "SPY", NDX: "QQQ", DJI: "DIA" };

/** plain-language recipe per component (shown under "How this is scored") */
export const EXPLAIN = {
  cot: "Looks at how large speculators (the CFTC’s non-commercial futures traders) are positioned, as a share of open interest. 70% of the score is where today’s net position sits within its own last three years (a percentile); 30% is how quickly it changed over the last one and four weeks. Net long is positive. Readings beyond the 95th or below the 5th percentile are flagged as crowded but not scored. For currency pairs it is the base currency minus the quote currency, with the US dollar counted as zero.",
  trend: "40% moving-average structure (is price above its 50- and 200-day averages, and is the 50 above the 200) and 60% volatility-adjusted momentum over about 1, 3 and 6 months. Price levels are used privately and not republished.",
  rates: "The gap between the two central banks’ policy rates (70% on the level of the gap, 30% on how it moved over six months). A positive reading means the base currency pays more. Policy rates stand in for 2-year yields, which are free only for the US.",
  macro: "Perigee’s own momentum index. For each country it takes z-scores of how jobs, inflation and growth are changing versus their own history, then averages the ones available. A pair uses the difference between its two countries and counts for less when fewer sub-indices exist. It is not a surprise index.",
  real_yield: "The 10-year TIPS real yield, scored on two things: its percentile versus five years and its 3-month change, both flipped so lower or falling real yields give a positive (gold-supportive) score.",
  usd: "Minus the trend score of the US dollar index: a weakening dollar supports gold, silver and oil, a strengthening one weighs on them.",
  sentiment: "Gold: the percentile of the geopolitical-risk index (higher risk is supportive). Indices: the average of the equity put/call percentile (read contrarian: lots of puts is bullish), VIX versus its 20-day average, and a derived-only investor-survey reading. Oil: VIX versus its 20-day average.",
  retail: "Would be the share of retail traders who are long, read contrarian. It needs a login or paid API, so it is currently unavailable and dropped from the score.",
};
