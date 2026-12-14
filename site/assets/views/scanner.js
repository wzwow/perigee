import { load } from "../data.js";
import { esc, fmtDate, num, sgn, cls, moon, dbar, biasChip, biasClass, COMP_SHORT, CLASS } from "../ui.js";

const MAJORS = ["EURUSD", "GBPUSD", "USDJPY", "USDCHF", "USDCAD", "AUDUSD", "NZDUSD"];
// Category filters. "mat" (metals & oil) is kept so older links and tests still work.
const GROUPS = [
  ["all", "All", () => true], ["fx", "FX", (k, a) => a.class === "fx"], ["maj", "FX majors", (k) => MAJORS.includes(k)], ["cross", "FX crosses", (k, a) => a.class === "fx" && !MAJORS.includes(k)],
  ["metal", "Metals", (k, a) => a.class === "metal"], ["oil", "Energy", (k, a) => a.class === "oil"], ["mat", "Metals & oil", (k, a) => a.class === "metal" || a.class === "oil"],
  ["idx", "Indices", (k, a) => a.class === "index"], ["yld", "Bonds (US 10Y yield)", (k, a) => a.class === "yield"],
];
const CAT_SHOW = ["all", "fx", "maj", "cross", "metal", "oil", "idx", "yld"];
const COMPS = ["cot", "trend", "rates", "macro", "real_yield", "usd", "sentiment"];
const BIAS = [["all", "Any bias"], ["bull", "Bullish (≥ +2)"], ["bear", "Bearish (≤ −2)"], ["neut", "Neutral"], ["na", "Insufficient data"]];
// Component-direction filters: "up" = the component score is ≥ +1, "down" = ≤ −1 (flat or missing rows are hidden).
const DIRS = [["up", "bullish (≥ +1)"], ["down", "bearish (≤ −1)"]];
const DIR_KEYS = ["trend", "cot", "macro", "rates", "real_yield", "usd", "sentiment"];
const VIEW_KEY = "perigee.scanner.view";
const last = (a) => { for (let i = a.length - 1; i >= 0; i--) if (a[i] != null) return [a[i], i]; return [null, -1]; };
const side = (t) => (t == null ? null : t >= 2 ? "bull" : t <= -2 ? "bear" : "neut");

function readQuery() {
  const h = location.hash, i = h.indexOf("?");
  return new URLSearchParams(i < 0 ? "" : h.slice(i + 1));
}
const store = { get() { try { return localStorage.getItem(VIEW_KEY); } catch { return null; } }, set(v) { try { localStorage.setItem(VIEW_KEY, v); } catch { /* storage blocked: view just isn't remembered */ } } };

export async function render(main, _arg, { scores: sc }) {
  const A = sc.assets;
  const hist = await load("score_history").catch(() => null);
  // Index of the score date in the history. The previous trading day is the entry right before it, only if it exists.
  const di = hist?.dates ? hist.dates.indexOf(sc.as_of) : -1;
  const at = (k, off) => { const t = hist?.assets?.[k]?.total; const i = di >= 0 ? di : (t ? t.length - 1 : -1); const j = i - off; return t && j >= 0 && j < t.length ? t[j] : null; };
  const delta = (k, n) => {
    const t = hist?.assets?.[k]?.total; if (!t) return null;
    const [v, i] = last(t); if (v == null || i - n < 0 || t[i - n] == null) return null; return v - t[i - n];
  };
  const prevDate = di > 0 ? hist.dates[di - 1] : null;
  const rows = Object.entries(A).map(([k, a]) => {
    const insuff = /Insufficient/.test(a.bias);
    const cur = at(k, 0), prev = at(k, 1);
    const d1 = insuff || cur == null || prev == null ? null : Math.round((cur - prev) * 100) / 100;
    const s0 = insuff ? null : side(cur), s1 = insuff || prev == null ? null : side(prev);
    return {
      k, a, name: a.display, cls: a.class, total: insuff ? null : a.total, cov: a.coverage, agr: a.agreement,
      d1, flip: s0 && s1 && s0 !== s1 ? { from: s1, to: s0 } : null, prevBiasSide: s1,
      d5: delta(k, 5), d20: delta(k, 20), old: Math.max(0, ...Object.values(a.components).map((c) => c.age_days || 0)),
      ...Object.fromEntries(COMPS.map((c) => [c, a.components[c]?.score ?? null])),
    };
  });
  const SIDE_WORD = { bull: "bullish", bear: "bearish", neut: "neutral" };

  // ---- state: URL query wins, then the remembered view, then defaults
  const q0 = readQuery();
  const pick = (v, allowed, dflt) => (allowed.includes(v) ? v : dflt);
  const st = {
    group: pick(q0.get("cat"), GROUPS.map((g) => g[0]), "all"),
    bias: pick(q0.get("bias"), BIAS.map((b) => b[0]), "all"),
    q: (q0.get("q") || "").slice(0, 40),
    setupsOnly: q0.get("setups") === "1",
    key: pick(q0.get("sort"), ["abs", "name", "cls", "total", "d1", "d5", "d20", "cov", "agr", "old", ...COMPS], "abs"),
    dir: q0.get("dir") === "asc" ? 1 : q0.get("dir") === "desc" ? -1 : -1,
    compact: false,
    comps: {},
  };
  const view = q0.get("view");
  st.compact = view ? view === "compact" : store.get() === "compact";
  DIR_KEYS.forEach((c) => { const v = q0.get(c); if (v === "up" || v === "down") st.comps[c] = v; });

  const writeQuery = () => {
    const p = new URLSearchParams();
    if (st.group !== "all") p.set("cat", st.group);
    if (st.bias !== "all") p.set("bias", st.bias);
    if (st.q.trim()) p.set("q", st.q.trim());
    if (st.setupsOnly) p.set("setups", "1");
    DIR_KEYS.forEach((c) => { if (st.comps[c]) p.set(c, st.comps[c]); });
    if (st.compact) p.set("view", "compact");
    if (st.key !== "abs") p.set("sort", st.key);
    if (st.dir === 1) p.set("dir", "asc");
    const s = p.toString();
    history.replaceState(history.state, "", location.pathname + location.search + "#/scanner" + (s ? "?" + s : ""));
  };

  const compSel = (c) => `<label>${COMP_SHORT[c]} <select id="cf-${c}" data-c="${c}" aria-label="${COMP_SHORT[c]} direction"><option value="">Any</option>${DIRS.map((d) => `<option value="${d[0]}"${st.comps[c] === d[0] ? " selected" : ""}>${d[1]}</option>`).join("")}</select></label>`;
  main.innerHTML = `
  <section aria-labelledby="t"><p class="eyebrow">Scanner · scores as of ${fmtDate(sc.as_of)}</p><h1 id="t">Every market, one sortable table</h1>
    <p class="lede">All ${rows.length} scorecards side by side. Sort by any column, filter by category, bias or the direction of a score component, and open a row for the full breakdown. Component columns show each −10…+10 sub-score; a dash means that component does not apply or has no fresh data, and grey italics mean its weight is 0% after the v1.1 tuning (shown for reference only). The address bar keeps your filters, so a filtered view can be bookmarked or shared.</p></section>

  <section class="sec" aria-labelledby="tsh">
    <div class="sec-h"><div><h2 id="tsh">Top setups</h2><p>Ranked by |score| × agreement across components. Needs |score| ≥ 2 and ≥ 60% coverage. “Long / short bias” describes the score’s direction, not a trade signal.</p></div></div>
    <div class="card"><div class="tscroll" tabindex="0" role="region" aria-label="Top setups table"><table class="tbl" id="tsTable"><thead><tr><th>#</th><th>Market</th><th>Direction</th><th class="r">Score</th><th class="r" title="${prevDate ? `Change since ${fmtDate(prevDate)}` : "Previous trading day not in the history"}">1d Δ</th><th class="r">Agreement</th><th>Main drivers</th></tr></thead>
      <tbody>${sc.top_setups.length ? sc.top_setups.map((s) => { const r = rows.find((x) => x.k === s.asset); return `<tr><td class="num">${s.rank}</td><th scope="row" style="text-align:left"><a href="#/asset/${s.asset}">${esc(A[s.asset].display)}</a></th>
        <td><span class="chip ${s.direction === "LONG" ? "bull" : "bear"}">${s.direction === "LONG" ? "▲ Long bias" : "▼ Short bias"}</span></td><td class="r num ${cls(s.total)}">${sgn(s.total)}</td><td class="r num">${dcell(r)}</td><td class="r num">${Math.round(s.agreement * 100)}%</td>
        <td class="small muted">${s.drivers.map((d) => `${COMP_SHORT[d.component] || d.component} ${sgn(d.score, 1)}`).join(" · ")}</td></tr>`; }).join("") : `<tr><td colspan="7" class="muted">No market meets the setup rules right now.</td></tr>`}</tbody></table></div></div>
  </section>

  <section class="sec" aria-labelledby="al">
    <div class="sec-h"><div><h2 id="al">All markets</h2><p id="count" aria-live="polite"></p></div></div>
    <div class="toolbar" role="search">
      <div class="seg" id="grp" role="group" aria-label="Filter by category">${GROUPS.filter((g) => CAT_SHOW.includes(g[0]) || g[0] === st.group).map((g) => `<button type="button" data-g="${g[0]}" aria-pressed="${g[0] === st.group}">${g[1]}</button>`).join("")}</div>
      <div class="toolrow">
        <label>Find <input id="q" type="search" placeholder="e.g. gold, EUR" autocomplete="off" aria-label="Search markets" value="${esc(st.q)}"></label>
        <label>Bias <select id="bias">${BIAS.map((b) => `<option value="${b[0]}"${b[0] === st.bias ? " selected" : ""}>${b[1]}</option>`).join("")}</select></label>
        <label class="chk"><input type="checkbox" id="setups"${st.setupsOnly ? " checked" : ""}> Top setups only</label>
        <div class="seg" id="dens" role="group" aria-label="Table view"><button type="button" data-d="roomy" aria-pressed="${!st.compact}">Roomy</button><button type="button" data-d="compact" aria-pressed="${st.compact}">Compact</button></div>
        <button type="button" class="btn" id="csv">Download CSV</button>
      </div>
    </div>
    <div class="toolbar compf" role="group" aria-label="Filter by score-component direction"><span class="small muted">Component direction:</span>${DIR_KEYS.map(compSel).join("")}<button type="button" class="btn" id="resetf">Reset filters</button></div>
    <div class="card" style="padding:6px 8px"><div class="tscroll" tabindex="0" role="region" aria-label="All markets table, scrollable"><table class="tbl scan" id="scan"></table></div></div>
    <p class="small muted" style="margin:10px 0 0">1d Δ is the score change since the previous trading day${prevDate ? ` (${fmtDate(prevDate)})` : ""}, in score points, from the reconstructed history; a dash means that day is missing. <span class="flip">⇄</span> marks a bias flip: the bias band (bullish ≥ +2, neutral, bearish ≤ −2) changed since that day. 1-week and 4-week changes are in score points too. “Oldest input” is the age in days of the stalest data feeding the score. Sources and as-of dates for every component are on each market’s page. Compact view hides the class, 1-week, 4-week, coverage, agreement and oldest-input columns and is remembered in this browser.</p>
  </section>`;

  const th = (k, l, r = true, extra = "") => `<th class="${r ? "r" : ""} ${extra}" aria-sort="${st.key === k ? (st.dir > 0 ? "ascending" : "descending") : "none"}"><button type="button" class="sortb" data-k="${k}">${l}<span aria-hidden="true">${st.key === k ? (st.dir > 0 ? " ▲" : " ▼") : ""}</span></button></th>`;
  const val = (r, k) => (k === "abs" ? (r.total == null ? null : Math.abs(r.total)) : r[k]);
  function dcell(r) {
    if (!r || r.d1 == null) return `<span class="faint" title="Previous trading day not available">—</span>`;
    const f = r.flip ? ` <span class="flip" title="Bias flipped from ${SIDE_WORD[r.flip.from]} to ${SIDE_WORD[r.flip.to]} since the previous trading day" aria-label="bias flipped from ${SIDE_WORD[r.flip.from]} to ${SIDE_WORD[r.flip.to]}">⇄</span>` : "";
    return `<span class="${cls(r.d1)}">${sgn(r.d1, 2)}</span>${f}`;
  }
  const filtered = () => {
    const f = GROUPS.find((g) => g[0] === st.group)[2], q = st.q.trim().toLowerCase();
    return rows.filter((r) => f(r.k, r.a) && (!q || (r.name + " " + r.k + " " + (r.a.long_name || "")).toLowerCase().includes(q))
      && (st.bias === "all" || (st.bias === "na" ? r.total == null : st.bias === "bull" ? r.total != null && r.total >= 2 : st.bias === "bear" ? r.total != null && r.total <= -2 : r.total != null && Math.abs(r.total) < 2))
      && (!st.setupsOnly || setupSet.has(r.k))
      && Object.entries(st.comps).every(([c, d]) => r[c] != null && (d === "up" ? r[c] >= 1 : r[c] <= -1)));
  };
  const setupSet = new Set(sc.top_setups.map((s) => s.asset));
  const cell = (v, ref, extra = "") => (v == null ? `<td class="r faint ${extra}">—</td>` : `<td class="r num ${extra} ${ref ? "ref" : cls(v)}"${ref ? ' title="Weight 0% in v1.1: reference only, does not move the total"' : ""}>${sgn(v, 1)}</td>`);
  const syncControls = () => {
    main.querySelectorAll("#grp button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.g === st.group));
    main.querySelector("#q").value = st.q; main.querySelector("#bias").value = st.bias; main.querySelector("#setups").checked = st.setupsOnly;
    main.querySelectorAll("#dens button").forEach((x) => x.setAttribute("aria-pressed", (x.dataset.d === "compact") === st.compact));
    DIR_KEYS.forEach((c) => { main.querySelector(`#cf-${c}`).value = st.comps[c] || ""; });
  };
  const draw = () => {
    const rs = filtered().sort((x, y) => {
      if (st.key === "name" || st.key === "cls") { const c = String(x[st.key]).localeCompare(String(y[st.key])); return c * st.dir; }
      const a = val(x, st.key), b = val(y, st.key);
      if (a == null && b == null) return 0; if (a == null) return 1; if (b == null) return -1; return (a - b) * st.dir;
    });
    const cp = st.compact ? " compact" : "";
    document.getElementById("scan").className = "tbl scan" + cp;
    const H = st.compact ? " hide-c" : "";
    document.getElementById("scan").innerHTML = `<thead><tr>${th("name", st.compact ? "Symbol" : "Market", false)}${th("cls", "Class", false, "hide-c")}${th("total", "Score")}<th>Bias</th>${th("d1", "1d Δ")}${th("d5", "1w Δ", true, "hide-c")}${th("d20", "4w Δ", true, "hide-c")}${COMPS.map((c) => th(c, COMP_SHORT[c])).join("")}${th("cov", "Cover", true, "hide-c")}${th("agr", "Agree", true, "hide-c")}${th("old", "Oldest", true, "hide-c")}</tr></thead>
      <tbody>${rs.length ? rs.map((r) => `<tr><th scope="row" style="text-align:left"><a href="#/asset/${r.k}" class="rowlink">${st.compact ? "" : moon(r.total, 22)}<span>${esc(st.compact ? r.k : r.name)}</span></a></th><td class="muted small hide-c">${esc(CLASS[r.cls] || r.cls)}</td>
        <td class="r" style="min-width:${st.compact ? 64 : 104}px">${r.total == null ? '<span class="chip na">n/a</span>' : `<span class="num ${cls(r.total)}">${sgn(r.total, 2)}</span>${st.compact ? "" : dbar(r.total)}`}</td><td>${biasChip(r.a.bias)}</td>
        <td class="r num nowrap">${dcell(r)}</td>${cell(r.d5, false, "hide-c")}${cell(r.d20, false, "hide-c")}${COMPS.map((c) => cell(r[c], r.a.components[c]?.reference_only)).join("")}<td class="r num hide-c">${Math.round(r.cov * 100)}%</td><td class="r num hide-c">${Math.round(r.agr * 100)}%</td><td class="r num hide-c ${r.old >= 30 ? "age-warn" : ""}">${r.old}d</td></tr>`).join("") : `<tr><td colspan="${12 + COMPS.length}" class="muted" style="padding:18px">No market matches these filters. <button type="button" class="btn" id="clear">Clear filters</button></td></tr>`}</tbody>`;
    if (st.compact) document.querySelectorAll("#scan .hide-c").forEach((e) => { e.hidden = true; });
    const active = st.group !== "all" || st.bias !== "all" || st.q.trim() || st.setupsOnly || Object.keys(st.comps).length;
    document.getElementById("count").textContent = `Showing ${rs.length} of ${rows.length} markets${active ? " (filters on)" : ""}.`;
    const cl = document.getElementById("clear"); if (cl) cl.onclick = reset;
    writeQuery();
    return rs;
  };
  const reset = () => { Object.assign(st, { group: "all", bias: "all", q: "", setupsOnly: false, comps: {} }); syncControls(); draw(); };
  main.querySelector("#scan").addEventListener("click", (e) => { const b = e.target.closest("button.sortb"); if (!b) return; if (st.key === b.dataset.k) st.dir = -st.dir; else { st.key = b.dataset.k; st.dir = b.dataset.k === "name" || b.dataset.k === "cls" ? 1 : -1; } draw(); main.querySelector(`#scan button[data-k="${st.key}"]`)?.focus(); });
  main.querySelector("#grp").addEventListener("click", (e) => { const b = e.target.closest("button"); if (!b) return; st.group = b.dataset.g; syncControls(); draw(); });
  main.querySelector("#q").addEventListener("input", (e) => { st.q = e.target.value; draw(); });
  main.querySelector("#bias").addEventListener("change", (e) => { st.bias = e.target.value; draw(); });
  main.querySelector("#setups").addEventListener("change", (e) => { st.setupsOnly = e.target.checked; draw(); });
  main.querySelector("#dens").addEventListener("click", (e) => { const b = e.target.closest("button"); if (!b) return; st.compact = b.dataset.d === "compact"; store.set(st.compact ? "compact" : "roomy"); syncControls(); draw(); });
  main.querySelector(".compf").addEventListener("change", (e) => { const s = e.target.closest("select[data-c]"); if (!s) return; if (s.value) st.comps[s.dataset.c] = s.value; else delete st.comps[s.dataset.c]; draw(); });
  main.querySelector("#resetf").addEventListener("click", reset);
  main.querySelector("#csv").addEventListener("click", () => {
    const rs = draw(), q = (v) => (v == null ? "" : /[",\n]/.test(String(v)) ? `"${String(v).replace(/"/g, '""')}"` : v);
    const head = ["market", "class", "score", "bias", "change_1d", "bias_flip", "change_1w", "change_4w", ...COMPS, "coverage_pct", "agreement_pct", "oldest_input_days"];
    const body = rs.map((r) => [r.name, r.cls, r.total, r.a.bias, r.d1?.toFixed(2), r.flip ? `${r.flip.from}->${r.flip.to}` : "", r.d5?.toFixed(2), r.d20?.toFixed(2), ...COMPS.map((c) => r[c]), Math.round(r.cov * 100), Math.round(r.agr * 100), r.old].map(q).join(","));
    const blob = new Blob([`# Perigee scores as of ${sc.as_of}. Research tool, not financial advice. Derived scores; sources on each market page.\n` + [head.join(","), ...body].join("\n")], { type: "text/csv" });
    const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = `perigee-scores-${sc.as_of}.csv`; document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  });
  draw();
  return "Scanner";
}
