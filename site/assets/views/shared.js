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
