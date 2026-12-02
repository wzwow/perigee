import { load } from "../data.js";
import { esc, fmtDate, num, sgn } from "../ui.js";
import { lineChart } from "../charts.js";
import { srcLine } from "./shared.js";

const TABS = [["labour", "Labour"], ["growth", "Growth"], ["inflation", "Inflation"]];
const COL = ["#e9c46a", "#8fb4ff", "#62d6b4", "#f58ac0", "#ff9f6b", "#c79bff", "#7fd6e8"];
const fmt = (s, v) => (s.unit.includes("%") ? num(v, 1) + "%" : Math.abs(v) >= 1000 ? Math.round(v).toLocaleString("en-GB") : num(v, 1));

export async function render(main, sub) {
  let E = null; try { E = await load("economy"); } catch (e) { console.warn(e); }
  const S = E?.series || {};
  main.innerHTML = `
  <section aria-labelledby="t"><p class="eyebrow">Economy · United States</p><h1 id="t">The data behind the macro score</h1>
    <p class="lede">Long histories for the main US labour, growth and inflation releases, straight from the Federal Reserve’s FRED database. Rates of change are computed here from the published index levels and labelled as such. For other countries see the <a href="#/macro">Macro heatmap</a>.</p></section>
  <div class="tabs" role="tablist" aria-label="Economy sections" style="margin-top:22px">${TABS.map(([id, l]) => `<button type="button" role="tab" id="tab-${id}" data-tab="${id}" aria-controls="panel-${id}" aria-selected="false" tabindex="-1">${l}</button>`).join("")}</div>
  ${TABS.map(([id]) => `<section class="tabpanel" role="tabpanel" id="panel-${id}" aria-labelledby="tab-${id}" hidden></section>`).join("")}
  <section class="sec" aria-labelledby="na"><div class="sec-h"><div><h2 id="na">Not available</h2><p>Shown so the gaps are visible. Nothing here is estimated.</p></div></div>
    <div class="grid g3">
      <div class="unavail"><h3>Release calendar &amp; consensus forecasts</h3><p><b>Unavailable.</b> Upcoming release dates with forecast, previous and actual values come from paid or login-only feeds. Each chart above shows the latest published reading and its date.</p></div>
      <div class="unavail"><h3>Surprise vs forecast</h3><p><b>Unavailable.</b> Surprise needs the consensus forecast, which is licensed. Perigee’s momentum index measures change versus the series’ own history instead.</p></div>
      <div class="unavail"><h3>Other countries’ long histories</h3><p>The <a href="#/macro">Macro page</a> shows the latest run for Europe, the UK, Japan, Canada, Australia, New Zealand and Switzerland (Eurostat, ONS, OECD). Deeper histories are not published here.</p></div>
    </div></section>`;

  const built = new Set(), tabs = [...main.querySelectorAll('[role="tab"]')];
  const panel = (id) => {
    const host = main.querySelector("#panel-" + id), ids = Object.keys(S).filter((k) => S[k].tab === id), miss = (E?.missing || []).filter((m) => m.tab === id);
    if (!ids.length && !miss.length) { host.innerHTML = `<div class="unavail"><h3>Not available this run</h3><p>${E ? "No series in this group." : "The economy data file could not be loaded."} Nothing is estimated in its place.</p></div>`; return; }
    host.innerHTML = `<div class="grid gauto" style="grid-template-columns:repeat(auto-fill,minmax(210px,1fr));margin-bottom:16px">${ids.map((k) => {
      const s = S[k], d = s.latest - s.prev;
      return `<div class="card flat"><span class="tag">${esc(s.title)}</span><div class="pc-big">${fmt(s, s.latest)}</div><div class="small muted">${esc(s.unit)} · ${fmtDate(s.latest_date)}<br>prior ${fmt(s, s.prev)} (${sgn(d, Math.abs(d) >= 100 ? 0 : 2)}) · 10-year percentile ${num(s.pct10y, 0)}</div></div>`;
    }).join("")}</div><div class="grid g2" id="g-${id}"></div>`;
    const g = host.querySelector("#g-" + id);
    ids.forEach((k, i) => {
      const s = S[k], d = document.createElement("div"); d.className = "card"; g.appendChild(d);
      try {
        lineChart(d, { title: s.title, sub: `${s.blurb} Unit: ${s.unit}.`, series: [{ name: s.title, color: COL[i % COL.length], d: s.d, v: s.v, step: s.freq !== "D" && s.freq !== "W" }], fmt: (v) => fmt(s, v), zero: s.how === "diff" || /y\/y|SAAR/.test(s.unit), defaultRange: "5Y", source: srcLine(s.meta) + (s.how !== "level" ? " · transformation computed by Perigee" : "") });
      } catch (e) { console.warn(e); d.innerHTML = `<div class="unavail"><h3>${esc(s.title)}</h3><p>Not available this run.</p></div>`; }
    });
    miss.forEach((m) => { const d = document.createElement("div"); d.className = "unavail"; d.innerHTML = `<h3>${esc(m.title)}</h3><p>Not available this run: the source failed to refresh. Nothing is estimated in its place.</p>`; g.appendChild(d); });
  };
  const show = (id, push) => {
    if (!TABS.some((t) => t[0] === id)) id = "labour";
    tabs.forEach((t) => { const on = t.dataset.tab === id; t.setAttribute("aria-selected", on); t.tabIndex = on ? 0 : -1; });
    main.querySelectorAll(".tabpanel").forEach((p) => { p.hidden = p.id !== "panel-" + id; });
    if (!built.has(id)) { built.add(id); panel(id); }
    if (push) history.replaceState(null, "", `#/economy${id === "labour" ? "" : "/" + id}`);
  };
  main.querySelector(".tabs").addEventListener("click", (e) => { const b = e.target.closest("[role=tab]"); if (b) show(b.dataset.tab, true); });
  main.querySelector(".tabs").addEventListener("keydown", (e) => {
    const i = tabs.indexOf(document.activeElement); if (i < 0) return;
    const n = e.key === "ArrowRight" ? (i + 1) % tabs.length : e.key === "ArrowLeft" ? (i + tabs.length - 1) % tabs.length : -1;
    if (n >= 0) { e.preventDefault(); tabs[n].focus(); show(tabs[n].dataset.tab, true); }
  });
  show(sub || "labour", false);
  return "Economy";
}
