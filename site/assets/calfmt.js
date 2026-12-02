// Economic-calendar helpers shared by the Calendar view, the overview and the gold page.
// Never invents values: null stays blank. Times from the provider are UTC; Singapore and local times are conversions.
import { esc, fmtSGT } from "./ui.js";

export const FORECAST_NOTICE = "Forecasts are unverified: the provider doesn’t state where they come from.";
export const SGT = "Asia/Singapore";
// Main release time-zone per country code (a conversion convenience, not provider data; EU = euro-area / ECB, Frankfurt).
const ZONES = {
  US: ["America/New_York", "en-US"], CA: ["America/Toronto", "en-CA"], GB: ["Europe/London", "en-GB"], EU: ["Europe/Berlin", "en-GB"],
  CH: ["Europe/Zurich", "en-GB"], JP: ["Asia/Tokyo", null, "JST"], AU: ["Australia/Sydney", "en-AU"], NZ: ["Pacific/Auckland", "en-NZ"],
};
const dayKey = new Intl.DateTimeFormat("en-CA", { timeZone: SGT, year: "numeric", month: "2-digit", day: "2-digit" });
const dayLbl = new Intl.DateTimeFormat("en-GB", { timeZone: SGT, weekday: "short", day: "numeric", month: "short" });
const hm = new Intl.DateTimeFormat("en-GB", { timeZone: SGT, hour: "2-digit", minute: "2-digit", hour12: false });
const shortDay = new Intl.DateTimeFormat("en-GB", { timeZone: "UTC", day: "numeric", month: "short" });

export const sgtDay = (iso) => dayKey.format(new Date(iso));          // 'YYYY-MM-DD' in Singapore
export const sgtDayLabel = (iso) => dayLbl.format(new Date(iso));     // 'Wed 2 Dec'
export const sgtTime = (iso) => hm.format(new Date(iso));             // '21:30'
export const isExact = (e) => e.timeMode === "exact";

export function localTime(e) {
  const z = ZONES[e.countryCode]; if (!z || !isExact(e)) return "";
  const d = new Date(e.time);
  const t = new Intl.DateTimeFormat("en-GB", { timeZone: z[0], hour: "2-digit", minute: "2-digit", hour12: false }).format(d);
  let ab = z[2];
  if (!ab) {
    const part = new Intl.DateTimeFormat(z[1], { timeZone: z[0], timeZoneName: "short" }).formatToParts(d).find((p) => p.type === "timeZoneName");
    ab = part ? part.value : z[0];
  }
  const ymd = (tz) => new Intl.DateTimeFormat("en-CA", { timeZone: tz }).format(d);
  const l = ymd(z[0]), sg = ymd(SGT);
  return `${t} ${ab}${l < sg ? " (day before)" : l > sg ? " (day after)" : ""}`;
}

/** value + unit as the provider describes it. null -> "" (blank stays blank). */
export function fmtVal(v, e) {
  if (v == null) return "";
  const d = e.digits ?? 1, neg = v < 0;
  let s = Math.abs(v).toLocaleString("en-GB", { minimumFractionDigits: d, maximumFractionDigits: d });
  const mult = { thousands: "K", millions: "M", billions: "B", none: "" }[e.multiplier] ?? "";
  s += mult;
  if (e.unit === "percent") s += "%";
  return (neg ? "−" : "") + s;
}

export const impChip = (i) => `<span class="chip imp ${esc(i)}" title="Importance as rated by the provider">${i === "high" ? "▲▲▲ High" : i === "medium" ? "▲▲ Medium" : i === "low" ? "▲ Low" : esc(i)}</span>`;

/** Next gold-relevant, high-impact US events: one line per release group (e.g. all four FOMC items = one), soonest first. */
export function upcomingGold(cal, n = 3, now = Date.now()) {
  const evs = (cal?.events || []).filter((e) => e.gold && e.importance === "high" && new Date(e.time).getTime() > now);
  const seen = new Map();
  for (const e of evs) {
    const k = e.gold + "|" + sgtDay(e.time);
    const cur = seen.get(k);
    const rank = (x) => (x.name === "Fed Interest Rate Decision" || x.name === "Nonfarm Payrolls" || x.name === "CPI m/m" ? 2 : x.forecast != null ? 1 : 0);
    if (!cur || rank(e) > rank(cur)) seen.set(k, e);
  }
  return [...seen.values()].sort((a, b) => a.time.localeCompare(b.time)).slice(0, n);
}

export function goldWidget(cal, { id = "gcal", n = 3 } = {}) {
  const ok = cal && cal.events && cal.events.length && cal.meta?.status !== "error" && cal.meta?.status !== "missing";
  const ups = ok ? upcomingGold(cal, n) : [];
  const stale = ok && cal.meta.status !== "ok" ? ` <span class="chip warn">${esc(cal.meta.status)}</span>` : "";
  const body = !ok ? `<p class="small muted" style="margin:6px 0 0">Calendar data is unavailable in this build.</p>`
    : ups.length ? `<ul class="cal-up">${ups.map((e) => `<li><span class="when"><b>${esc(sgtDayLabel(e.time))}</b> ${isExact(e) ? esc(sgtTime(e.time)) + " SGT" : "time tbc"}</span>
        <span class="what"><b>${esc(e.gold)}</b> <span class="muted">· ${esc(e.name)}</span></span>
        <span class="vals small muted">${e.forecast != null ? `Forecast <span class="fc">${esc(fmtVal(e.forecast, e))}</span> <em>(unverified)</em> · ` : ""}${e.previous != null ? `Previous ${esc(fmtVal(e.previous, e))}` : "No previous published"}</span></li>`).join("")}</ul>`
      : `<p class="small muted" style="margin:6px 0 0">No further high-impact US releases in the loaded two-week window.</p>`;
  return `<div class="card flat cal-card" id="${id}" aria-label="Upcoming gold-moving US events"><div style="display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap;align-items:baseline">
    <h3 style="margin:0">Next gold-moving US events${stale}</h3><a class="small" href="#/calendar">Full calendar →</a></div>
    ${body}<p class="small muted" style="margin:8px 0 0">US CPI/PCE, jobs report, FOMC and GDP rated high-impact by the provider. ${esc(FORECAST_NOTICE)}</p></div>`;
}
