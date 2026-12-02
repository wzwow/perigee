import { load } from "../data.js";
import { esc, fmtSGT } from "../ui.js";
import { srcLine } from "./shared.js";
import { FORECAST_NOTICE, sgtDay, sgtDayLabel, sgtTime, isExact, localTime, fmtVal, impChip, goldWidget } from "../calfmt.js";

const CCYS = ["USD", "EUR", "GBP", "JPY", "CAD", "AUD", "NZD", "CHF"];
const SHORT = new Intl.DateTimeFormat("en-GB", { timeZone: "UTC", day: "numeric", month: "short" });
const mondayOf = (ymd) => { const d = new Date(ymd + "T00:00:00Z"); d.setUTCDate(d.getUTCDate() - ((d.getUTCDay() + 6) % 7)); return d; };
const addDays = (d, n) => { const x = new Date(d); x.setUTCDate(x.getUTCDate() + n); return x; };
const IMP = [["medium", "Medium and high"], ["high", "High only"], ["low", "All (incl. low)"]];
const RANK = { high: 3, medium: 2, low: 1, none: 0 };

export async function render(main) {
  const cal = await load("calendar").catch(() => null);
  const now = Date.now(), today = sgtDay(new Date(now).toISOString());
  const thisMon = mondayOf(today);
  main.innerHTML = `
  <section aria-labelledby="t"><p class="eyebrow">Calendar · this week and next · Singapore time</p><h1 id="t">What’s being released, and when</h1>
    <p class="lede">Scheduled economic releases and central-bank events for the eight currencies Perigee scores. Times are shown in Singapore time (SGT) with the release’s local time beside them. Highlighted rows are US events that tend to move gold: CPI and PCE, the jobs report, FOMC decisions and Fed speakers, and US GDP.</p></section>
  <p class="chip warn forecast-banner" role="note" style="white-space:normal;margin-top:6px"><span aria-hidden="true">⚠</span> <b>${esc(FORECAST_NOTICE)}</b> Treat the forecast column as a rough guide, not a consensus you can rely on.</p>
  <section class="sec" aria-labelledby="cf"><h2 id="cf" class="sr-only">Calendar filters</h2><div class="card"><div class="toolrow">
    <label>Importance <select id="imp">${IMP.map(([v, l]) => `<option value="${v}">${l}</option>`).join("")}</select></label>
    <div class="seg" id="ccy" role="group" aria-label="Currency filter"><button type="button" data-c="all" aria-pressed="true">All</button>${CCYS.map((c) => `<button type="button" data-c="${c}" aria-pressed="false">${c}</button>`).join("")}</div>
    <label class="chk"><input type="checkbox" id="gold"> Gold-moving US events only</label>
    <label class="chk"><input type="checkbox" id="future"> Hide days already past</label>
    <button type="button" class="btn" id="jump">Jump to today</button>
    <span class="muted small" id="count" role="status" aria-live="polite"></span>
  </div></div></section>
  <section class="sec" aria-labelledby="ct"><h2 id="ct" class="sr-only">Calendar</h2><div class="card"><div class="tscroll" tabindex="0" role="region" aria-label="Economic calendar table"><table class="tbl cal" id="cal"></table></div></div>
    <div id="calmeta"></div></section>`;

  const meta = main.querySelector("#calmeta");
  if (!cal || !cal.events || !cal.events.length || cal.meta?.status === "missing" || cal.meta?.status === "error") {
    main.querySelector("#cal").innerHTML = `<tbody><tr><td class="muted">The calendar source returned no events in this build${cal?.meta?.error ? ` (${esc(cal.meta.error)})` : ""}. Nothing is filled in; try again after the next refresh.</td></tr></tbody>`;
    main.querySelector("#count").textContent = "";
    return "Calendar";
  }
  const st = { imp: "medium", ccy: "all", gold: false, future: false };
  const weekName = (mon) => { const diff = Math.round((mon - thisMon) / 6048e5); return diff === 0 ? "This week" : diff === 1 ? "Next week" : diff === -1 ? "Last week" : "Later"; };
  const draw = () => {
    const rs = cal.events.filter((e) => RANK[e.importance] >= RANK[st.imp] && (st.ccy === "all" || e.currency === st.ccy) && (!st.gold || e.gold) && (!st.future || sgtDay(e.time) >= today));
    let html = `<thead><tr><th>Time (SGT)</th><th>Local time</th><th>Ccy</th><th>Event</th><th>Importance</th><th class="r">Actual</th>
      <th class="r fc-h" title="${esc(FORECAST_NOTICE)}">Forecast <span class="chip warn unv" style="white-space:nowrap">unverified</span></th><th class="r">Previous</th></tr></thead><tbody>`;
    let lastWeek = "", lastDay = "";
    for (const e of rs) {
      const day = sgtDay(e.time), mon = mondayOf(day), wk = mon.toISOString().slice(0, 10);
      if (wk !== lastWeek) { lastWeek = wk; html += `<tr class="wk"><th colspan="8" scope="colgroup">${weekName(mon)} · ${SHORT.format(mon)} – ${SHORT.format(addDays(mon, 6))}</th></tr>`; }
      if (day !== lastDay) { lastDay = day; html += `<tr class="day"${day === today ? ' id="today-row"' : ""}><th colspan="8" scope="colgroup">${esc(sgtDayLabel(e.time))}${day === today ? ' <span class="chip gold">Today</span>' : ""}</th></tr>`; }
      const past = new Date(e.time).getTime() < now;
      const blank = '<span class="sr-only">not published</span>';
      const rev = e.revisedPrevious != null && e.revisedPrevious !== e.previous ? `<br><span class="faint small" title="The provider reports the previous reading was revised to this value">${e.previous != null ? "revised to " : "(revised) "}${e.previous != null ? esc(fmtVal(e.revisedPrevious, e)) : ""}</span>` : "";
      const prevCell = e.previous != null ? esc(fmtVal(e.previous, e)) : e.revisedPrevious != null ? esc(fmtVal(e.revisedPrevious, e)) : blank;
      html += `<tr class="${e.gold ? "gold-row" : ""}${past ? " past" : ""}">
        <td class="num nowrap">${isExact(e) ? esc(sgtTime(e.time)) : '<span class="muted" title="Provider gives no exact time">time tbc</span>'}</td>
        <td class="num nowrap small muted">${esc(localTime(e))}</td>
        <td><span class="chip ccy">${esc(e.currency)}</span></td>
        <td>${esc(e.name)}${e.type === "event" ? ' <span class="faint small">event</span>' : ""}${e.gold ? ` <span class="chip gold" title="US event that tends to move gold">Gold · ${esc(e.gold)}</span>` : ""}</td>
        <td>${impChip(e.importance)}</td>
        <td class="r num">${e.actual != null ? `<b>${esc(fmtVal(e.actual, e))}</b>` : blank}</td>
        <td class="r num fc">${e.forecast != null ? esc(fmtVal(e.forecast, e)) : blank}</td>
        <td class="r num">${prevCell}${rev}</td></tr>`;
    }
    if (!rs.length) html += `<tr><td colspan="8" class="muted">No events match these filters. Try “All (incl. low)” importance or All currencies.</td></tr>`;
    main.querySelector("#cal").innerHTML = html + "</tbody>";
    main.querySelector("#count").textContent = `Showing ${rs.length} of ${cal.events.length} events in the two-week window.`;
  };
  main.querySelector("#imp").addEventListener("change", (e) => { st.imp = e.target.value; draw(); });
  main.querySelector("#ccy").addEventListener("click", (e) => { const b = e.target.closest("button"); if (!b) return; st.ccy = b.dataset.c; main.querySelectorAll("#ccy button").forEach((x) => x.setAttribute("aria-pressed", x === b)); draw(); });
  main.querySelector("#gold").addEventListener("change", (e) => { st.gold = e.target.checked; draw(); });
  main.querySelector("#future").addEventListener("change", (e) => { st.future = e.target.checked; draw(); });
  main.querySelector("#jump").addEventListener("click", () => { const r = main.querySelector("#today-row") || main.querySelector("tr.day:not(.past)"); if (r) r.scrollIntoView({ block: "center", behavior: "smooth" }); });
  draw();
  meta.innerHTML = `
    ${cal.truncated ? '<p class="chip warn" style="white-space:normal">The provider’s response hit its row limit, so some later events may be missing.</p>' : ""}
    <p class="note" style="margin-top:12px">Blank cells mean the provider has not published a value (yet); nothing is estimated or filled in. A release with no exact clock time shows “time tbc”. Importance is the provider’s rating. “Gold” tags are Perigee’s own rule on the event name (US CPI/PCE, jobs report, FOMC, Fed speakers, US GDP).</p>
    <p class="note" style="margin-top:8px">Times: the provider supplies UTC; Singapore time and each country’s main local zone (euro area = Frankfurt) are converted by your browser. The calendar refreshes with each site build (weekdays, about four times a day), so an actual can appear several hours after a release. Window: ${esc(cal.window_from?.slice(0, 10) || "")} to ${esc(cal.window_to?.slice(0, 10) || "")} (UTC).</p>
    <div class="src-line">${srcLine(cal.meta)} · <b>Calendar data by <a href="https://biquote.io/" target="_blank" rel="noopener noreferrer">biquote.io</a></b> · <a href="${esc(cal.meta.terms_url || "https://biquote.io/terms")}" target="_blank" rel="noopener noreferrer">terms</a></div>`;
  return "Calendar";
}
