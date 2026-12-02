import { load } from "../data.js";
import { esc, fmtDate, num, sgn, cls, moon, dbar, biasChip, biasClass, COMP_SHORT, CLASS } from "../ui.js";

const MAJORS = ["EURUSD", "GBPUSD", "USDJPY", "USDCHF", "USDCAD", "AUDUSD", "NZDUSD"];
const GROUPS = [
  ["all", "All", () => true], ["maj", "FX majors", (k) => MAJORS.includes(k)], ["cross", "FX crosses", (k, a) => a.class === "fx" && !MAJORS.includes(k)],
  ["mat", "Metals & oil", (k, a) => a.class === "metal" || a.class === "oil"], ["idx", "Indices", (k, a) => a.class === "index"], ["yld", "US 10Y", (k, a) => a.class === "yield"],
];
const COMPS = ["cot", "trend", "rates", "macro", "real_yield", "usd", "sentiment"];
const BIAS = [["all", "Any bias"], ["bull", "Bullish (≥ +2)"], ["bear", "Bearish (≤ −2)"], ["neut", "Neutral"], ["na", "Insufficient data"]];

const last = (a) => { for (let i = a.length - 1; i >= 0; i--) if (a[i] != null) return [a[i], i]; return [null, -1]; };

export async function render(main, _arg, { scores: sc }) {
  const A = sc.assets;
  const hist = await load("score_history").catch(() => null);
  const delta = (k, n) => {
    const t = hist?.assets?.[k]?.total; if (!t) return null;
    const [v, i] = last(t); if (v == null || i - n < 0 || t[i - n] == null) return null; return v - t[i - n];
  };
  const rows = Object.entries(A).map(([k, a]) => ({
    k, a, name: a.display, cls: a.class, total: /Insufficient/.test(a.bias) ? null : a.total, cov: a.coverage, agr: a.agreement,
    d5: delta(k, 5), d20: delta(k, 20), old: Math.max(0, ...Object.values(a.components).map((c) => c.age_days || 0)),
    ...Object.fromEntries(COMPS.map((c) => [c, a.components[c]?.score ?? null])),
  }));
  const st = { group: "all", bias: "all", q: "", key: "abs", dir: -1, compact: false, setupsOnly: false };
  const setupSet = new Set(sc.top_setups.map((s) => s.asset));

  main.innerHTML = `
  <section aria-labelledby="t"><p class="eyebrow">Scanner · scores as of ${fmtDate(sc.as_of)}</p><h1 id="t">Every market, one sortable table</h1>
    <p class="lede">All ${rows.length} scorecards side by side. Sort by any column, filter by group or bias, and open a row for the full breakdown. Component columns show each −10…+10 sub-score; a dash means that component does not apply or has no fresh data, and grey italics mean its weight is 0% after the v1.1 tuning (shown for reference only).</p></section>

  <section class="sec" aria-labelledby="tsh">
    <div class="sec-h"><div><h2 id="tsh">Top setups</h2><p>Ranked by |score| × agreement across components. Needs |score| ≥ 2 and ≥ 60% coverage. “Long / short bias” describes the score’s direction, not a trade signal.</p></div></div>
    <div class="card"><div class="tscroll" tabindex="0" role="region" aria-label="Top setups table"><table class="tbl" id="tsTable"><thead><tr><th>#</th><th>Market</th><th>Direction</th><th class="r">Score</th><th class="r">Agreement</th><th>Main drivers</th></tr></thead>
      <tbody>${sc.top_setups.length ? sc.top_setups.map((s) => `<tr><td class="num">${s.rank}</td><th scope="row" style="text-align:left"><a href="#/asset/${s.asset}">${esc(A[s.asset].display)}</a></th>
        <td><span class="chip ${s.direction === "LONG" ? "bull" : "bear"}">${s.direction === "LONG" ? "▲ Long bias" : "▼ Short bias"}</span></td><td class="r num ${cls(s.total)}">${sgn(s.total)}</td><td class="r num">${Math.round(s.agreement * 100)}%</td>
        <td class="small muted">${s.drivers.map((d) => `${COMP_SHORT[d.component] || d.component} ${sgn(d.score, 1)}`).join(" · ")}</td></tr>`).join("") : `<tr><td colspan="6" class="muted">No market meets the setup rules right now.</td></tr>`}</tbody></table></div></div>
  </section>

  <section class="sec" aria-labelledby="al">
    <div class="sec-h"><div><h2 id="al">All markets</h2><p id="count" aria-live="polite"></p></div></div>
    <div class="toolbar" role="search">
      <div class="seg" id="grp" role="group" aria-label="Filter by group">${GROUPS.map((g) => `<button type="button" data-g="${g[0]}" aria-pressed="${g[0] === "all"}">${g[1]}</button>`).join("")}</div>
      <div class="toolrow">
        <label>Find <input id="q" type="search" placeholder="e.g. gold, EUR" autocomplete="off" aria-label="Search markets"></label>
        <label>Bias <select id="bias">${BIAS.map((b) => `<option value="${b[0]}">${b[1]}</option>`).join("")}</select></label>
        <label class="chk"><input type="checkbox" id="setups"> Top setups only</label>
        <div class="seg" id="dens" role="group" aria-label="Row density"><button type="button" data-d="roomy" aria-pressed="true">Roomy</button><button type="button" data-d="compact" aria-pressed="false">Compact</button></div>
        <button type="button" class="btn" id="csv">Download CSV</button>
      </div>
    </div>
    <div class="card" style="padding:6px 8px"><div class="tscroll" tabindex="0" role="region" aria-label="All markets table, scrollable"><table class="tbl scan" id="scan"></table></div></div>
    <p class="small muted" style="margin:10px 0 0">1-week and 4-week changes are in score points, from the reconstructed history. “Oldest input” is the age in days of the stalest data feeding the score. Sources and as-of dates for every component are on each market’s page.</p>
  </section>`;

  const th = (k, l, r = true) => `<th class="${r ? "r" : ""}" aria-sort="${st.key === k ? (st.dir > 0 ? "ascending" : "descending") : "none"}"><button type="button" class="sortb" data-k="${k}">${l}<span aria-hidden="true">${st.key === k ? (st.dir > 0 ? " ▲" : " ▼") : ""}</span></button></th>`;
  const val = (r, k) => (k === "abs" ? (r.total == null ? null : Math.abs(r.total)) : r[k]);
  const filtered = () => {
    const f = GROUPS.find((g) => g[0] === st.group)[2], q = st.q.trim().toLowerCase();
    return rows.filter((r) => f(r.k, r.a) && (!q || (r.name + " " + r.k + " " + (r.a.long_name || "")).toLowerCase().includes(q))
      && (st.bias === "all" || (st.bias === "na" ? r.total == null : st.bias === "bull" ? r.total != null && r.total >= 2 : st.bias === "bear" ? r.total != null && r.total <= -2 : r.total != null && Math.abs(r.total) < 2))
      && (!st.setupsOnly || setupSet.has(r.k)));
  };
  const cell = (v, ref) => (v == null ? `<td class="r faint">—</td>` : `<td class="r num ${ref ? "ref" : cls(v)}"${ref ? ' title="Weight 0% in v1.1: reference only, does not move the total"' : ""}>${sgn(v, 1)}</td>`);
  const draw = () => {
    const rs = filtered().sort((x, y) => {
      if (st.key === "name" || st.key === "cls") { const c = String(x[st.key]).localeCompare(String(y[st.key])); return c * st.dir; }
      const a = val(x, st.key), b = val(y, st.key);
      if (a == null && b == null) return 0; if (a == null) return 1; if (b == null) return -1; return (a - b) * st.dir;
    });
    document.getElementById("scan").className = "tbl scan" + (st.compact ? " compact" : "");
    document.getElementById("scan").innerHTML = `<thead><tr>${th("name", "Market", false)}${th("cls", "Class", false)}${th("total", "Score")}<th>Bias</th>${th("d5", "1w Δ")}${th("d20", "4w Δ")}${COMPS.map((c) => th(c, COMP_SHORT[c])).join("")}${th("cov", "Cover")}${th("agr", "Agree")}${th("old", "Oldest")}</tr></thead>
      <tbody>${rs.length ? rs.map((r) => `<tr><th scope="row" style="text-align:left"><a href="#/asset/${r.k}" class="rowlink">${st.compact ? "" : moon(r.total, 22)}<span>${esc(r.name)}</span></a></th><td class="muted small">${esc(CLASS[r.cls] || r.cls)}</td>
        <td class="r" style="min-width:104px">${r.total == null ? '<span class="chip na">n/a</span>' : `<span class="num ${cls(r.total)}">${sgn(r.total, 2)}</span>${st.compact ? "" : dbar(r.total)}`}</td><td>${biasChip(r.a.bias)}</td>
        ${cell(r.d5)}${cell(r.d20)}${COMPS.map((c) => cell(r[c], r.a.components[c]?.reference_only)).join("")}<td class="r num">${Math.round(r.cov * 100)}%</td><td class="r num">${Math.round(r.agr * 100)}%</td><td class="r num ${r.old >= 30 ? "age-warn" : ""}">${r.old}d</td></tr>`).join("") : `<tr><td colspan="${11 + COMPS.length}" class="muted" style="padding:18px">No market matches these filters. <button type="button" class="btn" id="clear">Clear filters</button></td></tr>`}</tbody>`;
    document.getElementById("count").textContent = `Showing ${rs.length} of ${rows.length} markets.`;
    const cl = document.getElementById("clear"); if (cl) cl.onclick = () => { Object.assign(st, { group: "all", bias: "all", q: "", setupsOnly: false }); document.getElementById("q").value = ""; document.getElementById("bias").value = "all"; document.getElementById("setups").checked = false; document.querySelectorAll("#grp button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.g === "all")); draw(); };
    return rs;
  };
  main.querySelector("#scan").addEventListener("click", (e) => { const b = e.target.closest("button.sortb"); if (!b) return; if (st.key === b.dataset.k) st.dir = -st.dir; else { st.key = b.dataset.k; st.dir = b.dataset.k === "name" || b.dataset.k === "cls" ? 1 : -1; } draw(); main.querySelector(`#scan button[data-k="${st.key}"]`)?.focus(); });
  main.querySelector("#grp").addEventListener("click", (e) => { const b = e.target.closest("button"); if (!b) return; st.group = b.dataset.g; main.querySelectorAll("#grp button").forEach((x) => x.setAttribute("aria-pressed", x.dataset.g === st.group)); draw(); });
  main.querySelector("#q").addEventListener("input", (e) => { st.q = e.target.value; draw(); });
  main.querySelector("#bias").addEventListener("change", (e) => { st.bias = e.target.value; draw(); });
  main.querySelector("#setups").addEventListener("change", (e) => { st.setupsOnly = e.target.checked; draw(); });
  main.querySelector("#dens").addEventListener("click", (e) => { const b = e.target.closest("button"); if (!b) return; st.compact = b.dataset.d === "compact"; main.querySelectorAll("#dens button").forEach((x) => x.setAttribute("aria-pressed", x.dataset.d === b.dataset.d)); draw(); });
  main.querySelector("#csv").addEventListener("click", () => {
    const rs = draw(), q = (v) => (v == null ? "" : /[",\n]/.test(String(v)) ? `"${String(v).replace(/"/g, '""')}"` : v);
    const head = ["market", "class", "score", "bias", "change_1w", "change_4w", ...COMPS, "coverage_pct", "agreement_pct", "oldest_input_days"];
    const body = rs.map((r) => [r.name, r.cls, r.total, r.a.bias, r.d5?.toFixed(2), r.d20?.toFixed(2), ...COMPS.map((c) => r[c]), Math.round(r.cov * 100), Math.round(r.agr * 100), r.old].map(q).join(","));
    const blob = new Blob([`# Perigee scores as of ${sc.as_of}. Research tool, not financial advice. Derived scores; sources on each market page.\n` + [head.join(","), ...body].join("\n")], { type: "text/csv" });
    const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = `perigee-scores-${sc.as_of}.csv`; document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  });
  draw();
  return "Scanner";
}
