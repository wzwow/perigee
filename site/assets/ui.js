// Small UI helpers: escaping, formatting (SGT), moon glyph, bars, chips. No dependencies.
export const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
export const TZ = "Asia/Singapore";

const dFmt = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
const dtFmt = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", hour12: false, timeZone: TZ });

/** date-only 'YYYY-MM-DD' (no timezone shift) */
const mFmt = new Intl.DateTimeFormat("en-GB", { month: "short", year: "numeric", timeZone: "UTC" });
export function fmtDate(s) {
  if (!s) return "n/a";
  if (/^\d{4}-\d\d-\d\d/.test(s)) return dFmt.format(new Date(s.slice(0, 10) + "T00:00:00Z"));
  if (/^\d{4}-\d\d$/.test(s)) return mFmt.format(new Date(s + "-01T00:00:00Z"));       // period 'YYYY-MM' (monthly series)
  const q = /^(\d{4})-Q([1-4])$/.exec(s); if (q) return `Q${q[2]} ${q[1]}`;                  // period 'YYYY-Qn'
  return String(s);
}
/** ISO instant (…Z) -> '2 Dec 2026, 11:25 SGT' */
export const fmtSGT = (iso) => (iso ? dtFmt.format(new Date(iso)).replace(",", "") + " SGT" : "n/a");
export const ageDays = (s, ref) => Math.round((new Date((ref || new Date().toISOString()).slice(0, 10)) - new Date(s.slice(0, 10))) / 864e5);

export const num = (x, d = 2) => (x == null || Number.isNaN(x) ? "—" : Number(x).toLocaleString("en-GB", { minimumFractionDigits: d, maximumFractionDigits: d }));
/** signed number with a real minus sign */
export const sgn = (x, d = 2) => { if (x == null) return "—"; const r = Number(Math.abs(x).toFixed(d)); return (r === 0 ? "" : x > 0 ? "+" : "−") + r.toLocaleString("en-GB", { minimumFractionDigits: d, maximumFractionDigits: d }); };
export const cls = (x, eps = 0.005) => (x == null ? "zero" : x > eps ? "pos" : x < -eps ? "neg" : "zero");
export const big = (x) => (x == null ? "—" : Math.abs(x) >= 1e6 ? (x / 1e6).toFixed(2) + "M" : Math.abs(x) >= 1e3 ? (x / 1e3).toFixed(1) + "k" : String(Math.round(x)));

export const biasClass = (b) => (/Bullish/.test(b) ? "bull" : /Bearish/.test(b) ? "bear" : "neut");
export const biasArrow = (b) => (/Strong Bullish/.test(b) ? "▲▲" : /Bullish/.test(b) ? "▲" : /Strong Bearish/.test(b) ? "▼▼" : /Bearish/.test(b) ? "▼" : "◆");
export const biasChip = (b) => `<span class="chip ${biasClass(b)}"><span aria-hidden="true">${biasArrow(b)}</span>${esc(b)}</span>`;

/** Moon glyph: lit fraction = (score+10)/20. Full moon = max bullish, new moon = max bearish, half = neutral. */
export function moon(score, size = 40, uid = Math.random().toString(36).slice(2, 7)) {
  const r = size / 2 - 1.5, c = size / 2;
  if (score == null) return `<svg class="moon" width="${size}" height="${size}" viewBox="0 0 ${size} ${size}" aria-hidden="true"><circle cx="${c}" cy="${c}" r="${r}" fill="none" stroke="#4b5578" stroke-dasharray="3 3"/></svg>`;
  const f = Math.max(0, Math.min(1, (score + 10) / 20));
  const k = Math.abs(1 - 2 * f) * r; // terminator ellipse x-radius
  let lit = "";
  if (f > 0.995) lit = `<circle cx="${c}" cy="${c}" r="${r}" fill="#efe9d6"/>`;
  else if (f > 0.005) {
    const sweep = f > 0.5 ? 1 : 0;
    lit = `<path d="M${c} ${c - r} A${r} ${r} 0 0 1 ${c} ${c + r} A${k.toFixed(2)} ${r} 0 0 ${sweep} ${c} ${c - r}Z" fill="#efe9d6"/>`;
  }
  return `<svg class="moon" width="${size}" height="${size}" viewBox="0 0 ${size} ${size}" aria-hidden="true"><circle cx="${c}" cy="${c}" r="${r}" fill="#222a3f" stroke="#3a4668" stroke-width="1"/>${lit}</svg>`;
}

/** diverging bar, value in [-10, 10] */
export function dbar(v, big = false) {
  if (v == null) return `<div class="dbar ${big ? "lg" : ""}" role="img" aria-label="no score"></div>`;
  const w = Math.min(50, Math.abs(v) * 5);
  return `<div class="dbar ${big ? "lg" : ""}" role="img" aria-label="score ${sgn(v)} of 10"><i class="${v >= 0 ? "p" : "n"}" style="width:${w}%"></i></div>`;
}

export const COMP = {
  cot: "Positioning (COT)", trend: "Trend", rates: "Rates & carry", macro: "Macro momentum", real_yield: "Real yield",
  usd: "US dollar", sentiment: "Sentiment", retail: "Retail sentiment",
};
export const COMP_SHORT = { cot: "COT", trend: "Trend", rates: "Rates", macro: "Macro", real_yield: "Real yld", usd: "USD", sentiment: "Senti", retail: "Retail" };
export const COMP_COLOR = { cot: "#e9c46a", trend: "#8fb4ff", rates: "#c79bff", macro: "#62d6b4", real_yield: "#ff9f6b", usd: "#7fd6e8", sentiment: "#f58ac0", retail: "#aab0c4" };
export const CLASS = { fx: "FX", metal: "Metal", oil: "Energy", index: "Index", yield: "Yield" };

export function srcLink(m, label) {
  const t = m.terms_risk ? ' <span class="chip warn" title="Terms-sensitive source: only derived scores are published">derived only</span>' : "";
  return `<a href="${esc(m.source_url)}" target="_blank" rel="noopener noreferrer">${esc(label || m.source_name)}</a>${t}`;
}
export const statusChip = (s) => (s === "ok" ? "" : s === "delayed" ? '<span class="chip warn">delayed</span>' : `<span class="chip na">${esc(s)}</span>`);

export function h(strings, ...vals) { return strings.reduce((a, s, i) => a + s + (vals[i] ?? ""), ""); }
